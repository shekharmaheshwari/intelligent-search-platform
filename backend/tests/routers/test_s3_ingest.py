# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""S3 ingest and rebuild through the shared batch writer: batching, replacement rebuilds, credentials."""
from __future__ import annotations

import json

import pytest

from isp.models import IndexMeta, IngestStatus
from isp.routers import batch_ingest, s3_connector as s3_router, s3_ingest
from isp.services.infra import collection_swap
from isp.services.infra import s3_connector as s3c
from tests.services.infra.test_s3_connector import BUCKET, FakeS3


@pytest.fixture
def env(monkeypatch):
    env = {"written": [], "batches": [], "clients": [], "swap": [], "doc_count": 0}

    async def get_index(_id):
        return IndexMeta(id="idx", name="Docs", description="", created_at="2026-12-30T00:00:00Z",
                         doc_count=env["doc_count"], chunking={"enabled": False})

    async def nothing(*_a, **_k):
        return None

    async def zero(*_a, **_k):
        return 0

    async def plan(*_a, **_k):
        return None

    async def dim(_model):
        return 1024

    def upsert(target, docs, _plan, **_k):
        env["batches"].append((target, len(docs)))
        env["written"] += docs
        return len(docs)

    from isp.routers import indexes as ix
    monkeypatch.setattr(s3_ingest.index_service, "get_index", get_index)
    monkeypatch.setattr(s3_ingest.index_service, "update_index", nothing)
    monkeypatch.setattr(s3_ingest.index_service, "set_status", nothing)
    monkeypatch.setattr(batch_ingest.index_service, "set_status", nothing)
    monkeypatch.setattr(s3_ingest.extension_service, "list_index_extensions", lambda _i: _async([]))
    monkeypatch.setattr(ix, "_chunking_plan", plan)
    monkeypatch.setattr(ix, "_embed_in_place", nothing)
    monkeypatch.setattr(ix, "_upsert", upsert)
    monkeypatch.setattr(ix, "_rebuild_dim", dim)
    monkeypatch.setattr(ix, "_restore_manual_docs", zero)
    monkeypatch.setattr(ix, "_reapply_field_config", lambda *_a: None)
    monkeypatch.setattr(ix, "_clear_applied", nothing)
    monkeypatch.setattr(ix, "_mark_chunked", nothing)
    monkeypatch.setattr(ix.index_service, "get_index", get_index)
    monkeypatch.setattr(ix.index_service, "update_index", nothing)
    monkeypatch.setattr(ix.ts, "count_documents", lambda _i: len(env["written"]))
    monkeypatch.setattr(ix.ts, "collection_name", lambda i: f"isp_{i}")
    monkeypatch.setattr(s3_ingest.embedding_service, "get_current_model", lambda: "voyage-3")
    monkeypatch.setattr(s3_ingest.ts, "create_collection", lambda *_a, **_k: None)
    monkeypatch.setattr(s3_ingest.ts, "count_documents", lambda _i: len(env["written"]))
    monkeypatch.setattr(collection_swap, "begin", lambda i, _d: env["swap"].append("begin") or f"{i}__next")
    monkeypatch.setattr(collection_swap, "switch", lambda i, st: env["swap"].append(f"switch:{st}"))
    monkeypatch.setattr(collection_swap, "discard", lambda st: env["swap"].append(f"discard:{st}"))

    def use(objects):
        fake = FakeS3(objects, page_size=100)

        def client(_cfg, credentials=None):
            env["clients"].append(credentials)
            return fake
        monkeypatch.setattr(s3c, "_client", client)
        return fake

    env["use"] = use
    return env


async def _async(value):
    return value


def _objects(n):
    return {f"data/{i:04d}.json": json.dumps([{"id": f"r{i}", "title": f"Record {i}"}]) for i in range(n)}


def _cfg(**kw):
    return {"type": "s3", "bucket": BUCKET, "read_all": True, **kw}


async def test_ingest_writes_batch_by_batch_while_reading(env):
    env["use"](_objects(1234))
    s = IngestStatus(index_id="idx", state="running")

    await s3_ingest.ingest("idx", _cfg(), [], s)

    assert s.state == "done" and s.indexed == 1234 and s.crawled == 1234 and s.total == 1234
    assert [n for _t, n in env["batches"]] == [500, 500, 234]
    assert {t for t, _n in env["batches"]} == {"idx"}             # appended to the live collection
    assert env["swap"] == []


async def test_ingest_applies_static_fields_and_s3_url(env):
    env["use"]({"docs/a.txt": "hello"})
    s = IngestStatus(index_id="idx", state="running")

    await s3_ingest.ingest("idx", _cfg(static_fields={"brand": "Acme"}), [], s)

    doc = env["written"][0]
    assert doc["brand"] == "Acme" and doc["url"] == f"s3://{BUCKET}/docs/a.txt" and doc["source_type"] == "s3"


async def test_rebuild_fills_a_replacement_and_switches_once_complete(env):
    env["use"](_objects(600))
    s = IngestStatus(index_id="idx", state="running")
    meta = await s3_ingest.index_service.get_index("idx")

    await s3_ingest.rebuild("idx", meta, _cfg(), s, None)

    assert s.state == "done" and s.indexed == 600
    assert {t for t, _n in env["batches"]} == {"idx__next"}
    assert env["swap"] == ["begin", "switch:idx__next"]


async def test_empty_rebuild_keeps_the_current_index(env):
    env["use"]({})
    s = IngestStatus(index_id="idx", state="running")
    meta = await s3_ingest.index_service.get_index("idx")

    with pytest.raises(ValueError, match="0 documents read"):
        await s3_ingest.rebuild("idx", meta, _cfg(), s, None)

    assert env["swap"] == ["begin", "discard:idx__next"]          # never switched


async def test_failed_read_mid_rebuild_keeps_the_current_index(env):
    fake = env["use"](_objects(3))
    fake.get_error = s3c_error("ExpiredToken")
    s = IngestStatus(index_id="idx", state="running")
    meta = await s3_ingest.index_service.get_index("idx")

    with pytest.raises(Exception, match="session token has expired"):
        await s3_ingest.rebuild("idx", meta, _cfg(), s, None)

    assert env["swap"][-1] == "discard:idx__next"


def s3c_error(code):
    from tests.services.infra.test_s3_connector import FakeClientError
    return FakeClientError(code)


async def test_credentials_reach_the_client_but_not_the_config(env):
    env["use"](_objects(2))
    creds = {"access_key_id": "ASIAEXAMPLE", "secret_access_key": "s3cr3t", "session_token": "tok"}
    s = IngestStatus(index_id="idx", state="running")

    await s3_ingest.ingest("idx", _cfg(), [], s, creds)

    assert env["clients"] == [creds]


def test_endpoint_helper_strips_credentials_and_keeps_saved_static_fields():
    from isp.models import S3ConnectorConfig
    cfg = S3ConnectorConfig(bucket=BUCKET, access_key_id="ASIAEXAMPLE", secret_access_key="s3cr3t")
    saved = {"type": "s3", "bucket": BUCKET, "static_fields": {"brand": "Acme"}}

    stored, creds = s3_router._to_store(cfg, saved)

    assert creds == {"access_key_id": "ASIAEXAMPLE", "secret_access_key": "s3cr3t"}
    assert "s3cr3t" not in json.dumps(stored) and "access_key_id" not in stored
    assert stored["static_fields"] == {"brand": "Acme"}            # form never sends it: kept
