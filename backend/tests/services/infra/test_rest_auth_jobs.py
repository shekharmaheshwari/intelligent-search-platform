# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
REST auth through whole ingest/rebuild jobs.

The jobs write the connector config back to the index when they finish; these
tests check that rotated refresh tokens and saved auth survive that write.
Storage, embeddings and Typesense are faked; HTTP goes to a fake API.
"""
import asyncio, copy
from urllib.parse import parse_qs

import httpx
import pytest

pytest.importorskip("redis")   # isp.routers imports it

from isp.models import IndexMeta
from isp.routers import indexes
from isp.services.infra import job_lock, rest_auth, rest_connector

DATA_URL = "https://api.example.com/products"
TOKEN_URL = "https://auth.example.com/oauth/token"


def _rotating_auth(rt="rt1"):
    return {"type": "oauth2", "token_url": TOKEN_URL, "grant_type": "refresh_token", "refresh_token": rt}


@pytest.fixture
def env(monkeypatch):
    """Fake DB + fake API. ``env["stored"]`` is the index row as the DB holds it."""
    rest_auth.clear_token_cache()
    st = {"stored": None, "requests": [], "statuses": [], "token_body": {"refresh_token": "rt2"}}

    def handler(req: httpx.Request) -> httpx.Response:
        st["requests"].append(req)
        if str(req.url).startswith(TOKEN_URL):
            return httpx.Response(200, json={"access_token": "at", "expires_in": 3600, **st["token_body"]})
        return httpx.Response(200, json={"items": [{"id": 1, "title": "Phone", "content": "A phone"}]})

    real = httpx.AsyncClient
    monkeypatch.setattr(rest_connector.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **kw))

    async def get_index(_id):
        return copy.deepcopy(st["stored"])

    async def update_index(m):
        st["stored"] = copy.deepcopy(m)

    async def set_status(s):
        st["statuses"].append(s.state)

    async def anoop(*a, **k):
        return None

    async def acquire(_id):
        return "lock"

    async def heartbeat(*a):
        await asyncio.sleep(3600)

    async def no_exts(_id):
        return []

    async def embed(texts, model=None):
        return [[0.0] for _ in texts]

    async def passthrough(items, _exts):
        return items

    async def zero(*a, **k):
        return 0

    for obj, name, val in [
        (job_lock, "acquire", acquire), (job_lock, "release", anoop), (job_lock, "heartbeat", heartbeat),
        (indexes.index_service, "get_index", get_index),
        (indexes.index_service, "update_index", update_index),
        (indexes.index_service, "set_status", set_status),
        (indexes.extension_service, "list_index_extensions", no_exts),
        (indexes.embedding_service, "embed_texts", embed),
        (indexes.embedding_service, "get_current_model", lambda: "m"),
        (indexes.ts, "create_collection", lambda *a, **k: None),
        (indexes.ts, "drop_collection", lambda *a, **k: None),
        (indexes.ts, "get_vec_dim", lambda: 1),
        (indexes.ts, "count_documents", lambda *a: 1),
        (indexes.ts, "upsert_to_collection", lambda *a, **k: 1),
        (indexes, "_chunking_plan", anoop),
        (indexes, "_mark_chunked", anoop),
        (indexes, "_clear_applied", anoop),
        (indexes, "_restore_manual_docs", zero),
        (indexes, "_upsert", lambda *a, **k: 1),
        (indexes, "apply_extensions", passthrough),
        (indexes, "_generic_catalog_mapper", lambda item, i: {"id": str(i), "display": "Phone"}),
        (indexes.suggestion_service, "seed_suggestions_from_index", anoop),
        (indexes.image_index_service, "index_images_until_settled", anoop),
    ]:
        monkeypatch.setattr(obj, name, val)
    from isp.services.domain import affinity_service
    monkeypatch.setattr(affinity_service, "discover_and_save", anoop)
    yield st
    rest_auth.clear_token_cache()


def _store(env, connector: dict, **meta):
    env["stored"] = IndexMeta(id="idx1", name="Phones", description="", created_at="2026-01-01",
                              connectors=[copy.deepcopy(connector)], **meta)


def _token_requests(env):
    return [r for r in env["requests"] if str(r.url).startswith(TOKEN_URL)]


def test_ingest_keeps_rotated_refresh_token_after_completion(env):
    connector = {"type": "rest", "url": DATA_URL, "auth": _rotating_auth()}
    _store(env, connector)
    asyncio.run(indexes._run_ingest("idx1", copy.deepcopy(connector)))
    assert env["statuses"][-1] == "done"
    assert env["stored"].connectors[0]["auth"]["refresh_token"] == "rt2"


def test_rebuild_keeps_rotated_refresh_token_after_completion(env):
    connector = {"type": "rest", "url": DATA_URL, "auth": _rotating_auth()}
    _store(env, connector)
    asyncio.run(indexes._run_rebuild("idx1", copy.deepcopy(connector)))
    assert env["statuses"][-1] == "done"
    assert env["stored"].connectors[0]["auth"]["refresh_token"] == "rt2"
    # The rebuild fetches twice; the second fetch reuses the access token instead
    # of spending the (now invalid) original refresh token.
    assert len(_token_requests(env)) == 1


def test_catalog_write_back_rebuild_keeps_rotated_refresh_token(env):
    connector = {"type": "rest", "url": DATA_URL, "auth": _rotating_auth()}
    _store(env, connector, external_collection="catalog", external_filter="_isp_type:=phone")
    asyncio.run(indexes._run_rebuild("idx1", copy.deepcopy(connector)))
    assert env["statuses"][-1] == "done"
    assert env["stored"].connectors[0]["auth"]["refresh_token"] == "rt2"


def test_rebuild_without_auth_keeps_saved_auth(env):
    saved = {"type": "rest", "url": DATA_URL,
             "auth": {"type": "api_key", "key_name": "X-API-Key", "key_value": "k1"}}
    _store(env, saved)
    # The Rebuild API sends ``auth: None`` when the caller leaves it out.
    asyncio.run(indexes._run_rebuild("idx1", {"type": "rest", "url": DATA_URL, "auth": None}))
    assert env["statuses"][-1] == "done"
    assert env["stored"].connectors[0]["auth"]["key_value"] == "k1"
    assert env["requests"][0].headers["X-API-Key"] == "k1"


def test_rebuild_with_auth_replaces_saved_auth(env):
    _store(env, {"type": "rest", "url": DATA_URL,
                 "auth": {"type": "api_key", "key_name": "X-API-Key", "key_value": "old"}})
    new_auth = {"type": "api_key", "key_name": "X-API-Key", "key_value": "new"}
    asyncio.run(indexes._run_rebuild("idx1", {"type": "rest", "url": DATA_URL, "auth": new_auth}))
    assert env["stored"].connectors[0]["auth"]["key_value"] == "new"
    assert env["requests"][0].headers["X-API-Key"] == "new"


def test_next_job_uses_the_saved_rotated_token(env):
    """Simulates a restart: in-memory rotation is gone, only the DB value remains."""
    connector = {"type": "rest", "url": DATA_URL, "auth": _rotating_auth()}
    _store(env, connector)
    asyncio.run(indexes._run_rebuild("idx1", copy.deepcopy(connector)))
    rest_auth.clear_token_cache()            # restart
    env["token_body"] = {"refresh_token": "rt3"}
    asyncio.run(indexes._run_rebuild("idx1", copy.deepcopy(env["stored"].connectors[0])))
    second = _token_requests(env)[-1]
    assert parse_qs(second.content.decode())["refresh_token"] == ["rt2"]
    assert env["stored"].connectors[0]["auth"]["refresh_token"] == "rt3"
