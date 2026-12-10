# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
What runs after documents are indexed: catalog suggestions and affinity
discovery. A first ingest must leave the Personalisation tab populated without
a manual Re-discover; later ingests (scheduled refreshes) must keep the
operator's tuned dimensions.
"""
from __future__ import annotations

import pytest

from isp.models import IndexMeta
from isp.routers import indexes as router
from isp.services.domain import affinity_service
from isp.services.infra import job_lock

TUNED = [{"field": "brand", "label": "Brand", "boost": 0.4, "enabled": False, "values": ["a", "b"]}]


@pytest.fixture
def ingest_env(monkeypatch):
    """A REST ingest with every external call faked; records the post-index steps."""
    env = {"dims": [], "calls": []}

    async def get_index(idx_id):
        return IndexMeta(id=idx_id, name="n", description="", created_at="x",
                         affinity_dimensions=list(env["dims"]))

    async def noop(*a, **k):
        return None

    async def none_list(*a, **k):
        return []

    async def fetch_and_parse(cfg, **k):
        return [{"id": "1", "title": "Kiwi", "content": "fruit", "url": ""}]

    async def acquire(idx_id):
        return "tok"

    async def seed(idx_id):
        env["calls"].append("suggestions")
        return 1

    async def discover_and_save(idx_id):
        env["calls"].append("affinity")
        return []

    async def plan(*a, **k):
        return None

    async def embed(texts, model=None):
        return [[0.0] for _ in texts]

    monkeypatch.setattr(job_lock, "acquire", acquire)
    monkeypatch.setattr(job_lock, "release", noop)
    monkeypatch.setattr(job_lock, "heartbeat", noop)
    monkeypatch.setattr(router.index_service, "set_status", noop)
    monkeypatch.setattr(router.index_service, "get_index", get_index)
    monkeypatch.setattr(router.index_service, "update_index", noop)
    monkeypatch.setattr(router.extension_service, "list_index_extensions", none_list)
    monkeypatch.setattr(router.rest_connector, "fetch_and_parse", fetch_and_parse)
    monkeypatch.setattr(router.ts, "create_collection", lambda *a, **k: None)
    monkeypatch.setattr(router.ts, "count_documents", lambda idx_id: 1)
    monkeypatch.setattr(router, "_chunking_plan", plan)
    monkeypatch.setattr(router, "_mark_chunked", noop)
    monkeypatch.setattr(router, "_upsert", lambda idx_id, docs, plan, **k: len(docs))
    monkeypatch.setattr(router.embedding_service, "embed_texts", embed)
    monkeypatch.setattr(router.embedding_service, "get_current_model", lambda: "m")
    monkeypatch.setattr(router.image_index_service, "index_images_until_settled", noop)
    monkeypatch.setattr(router.suggestion_service, "seed_suggestions_from_index", seed)
    monkeypatch.setattr(affinity_service, "discover_and_save", discover_and_save)
    return env


REST = {"type": "rest", "url": "https://example.com/items"}


async def test_first_ingest_discovers_affinity_dimensions(ingest_env):
    await router._run_ingest("idx", REST)
    assert ingest_env["calls"] == ["suggestions", "affinity"]


async def test_refresh_ingest_keeps_tuned_dimensions(ingest_env):
    ingest_env["dims"] = TUNED
    await router._run_ingest("idx", REST)
    assert ingest_env["calls"] == ["suggestions"]


async def test_failed_ingest_runs_no_post_index_steps(ingest_env, monkeypatch):
    async def boom(cfg, **k):
        raise RuntimeError("source down")

    monkeypatch.setattr(router.rest_connector, "fetch_and_parse", boom)
    await router._run_ingest("idx", REST)
    assert ingest_env["calls"] == []


@pytest.mark.parametrize("dims, expected", [([], ["suggestions", "affinity"]), (TUNED, ["suggestions"])])
async def test_sitemap_ingest_follows_the_same_rule(ingest_env, monkeypatch, dims, expected):
    async def batched(idx_id, connector_cfg, cfg, ext_records, transform_exts, s):
        s.state = "done"

    ingest_env["dims"] = dims
    monkeypatch.setattr(router, "_ingest_sitemap_batched", batched)
    await router._run_ingest("idx", {"type": "sitemap", "url": "https://example.com/sitemap.xml"})
    assert ingest_env["calls"] == expected


async def test_a_failing_suggestion_seed_does_not_skip_discovery(ingest_env, monkeypatch):
    async def broken(idx_id):
        raise RuntimeError("no extension runtime")

    monkeypatch.setattr(router.suggestion_service, "seed_suggestions_from_index", broken)
    await router._after_index("idx", run="ingest", discover_affinity=True)   # must not raise
    assert ingest_env["calls"] == ["affinity"]
