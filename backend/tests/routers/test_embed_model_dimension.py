"""Choosing a model in the create wizard, and sitemap ingests that write nothing.

The wizard creates the index (collection sized for the global model, e.g. 384-d
MiniLM) before the user picks a model. Picking Voyage (1024-d) only stored the
name, so every vector of the first ingest was rejected, and the sitemap job
still reported "done" with 0 of 1,000 pages indexed.
"""
from types import SimpleNamespace

import pytest

import isp.routers.indexes as router

_REAL_MATCH = router._match_empty_collection_dim


class FakeTs:
    def __init__(self, dim, records):
        self.dim, self.records, self.calls = dim, records, []

    def collection_vec_dim(self, idx_id):
        return self.dim

    def record_count(self, idx_id):
        return self.records

    def set_collection_vec_dim(self, idx_id, dim):
        self.calls.append(("set_collection_vec_dim", idx_id, dim))


def test_empty_collection_takes_the_new_model_dimension(monkeypatch):
    fake = FakeTs(dim=384, records=0)
    monkeypatch.setattr(router, "ts", fake)
    router._match_empty_collection_dim("idx", 1024)
    assert fake.calls == [("set_collection_vec_dim", "idx", 1024)]


@pytest.mark.parametrize("dim, records", [(1024, 0), (384, 5), (None, 0)])
def test_collection_is_left_alone(monkeypatch, dim, records):
    """Same dimension, a populated collection (needs a rebuild), or no collection."""
    fake = FakeTs(dim=dim, records=records)
    monkeypatch.setattr(router, "ts", fake)
    router._match_empty_collection_dim("idx", 1024)
    assert fake.calls == []


# ── PUT /embed-model holds the job lock and refuses while an ingest runs ──────

@pytest.fixture
def model_env(monkeypatch):
    from isp.services.infra import job_lock
    env = {"status": None, "token": "tok", "events": []}
    meta = SimpleNamespace(id="idx", external_collection="", embed_model="")

    async def resolve(idx_id):
        return meta

    async def get_status(idx_id):
        return env["status"]

    async def acquire(idx_id):
        env["events"].append("acquire")
        return env["token"]

    async def release(idx_id, token):
        env["events"].append("release")

    async def update_index(m):
        env["events"].append(("saved", m.embed_model))

    async def dim_for(model):
        return 1024

    monkeypatch.setattr(router, "_resolve_index", resolve)
    monkeypatch.setattr(router.index_service, "get_status", get_status)
    monkeypatch.setattr(router.index_service, "update_index", update_index)
    monkeypatch.setattr(router, "_vec_dim_for", dim_for)
    monkeypatch.setattr(router, "_match_empty_collection_dim",
                        lambda idx, dim: env["events"].append(("match", dim)))
    monkeypatch.setattr(job_lock, "acquire", acquire)
    monkeypatch.setattr(job_lock, "release", release)
    env["meta"] = meta
    return env


@pytest.mark.asyncio
async def test_model_change_runs_under_the_job_lock(model_env):
    await router.set_embed_model("idx", router.EmbedModelUpdate(model_id="voyage-3"))
    assert model_env["events"] == ["acquire", ("saved", "voyage-3"), ("match", 1024), "release"]


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["queued", "running"])
async def test_model_change_refused_while_ingest_is_active(model_env, state):
    model_env["status"] = SimpleNamespace(state=state)
    with pytest.raises(router.HTTPException) as e:
        await router.set_embed_model("idx", router.EmbedModelUpdate(model_id="voyage-3"))
    assert e.value.status_code == 409
    assert model_env["events"] == [] and model_env["meta"].embed_model == ""


@pytest.mark.asyncio
async def test_model_change_refused_when_lock_is_held(model_env):
    model_env["token"] = None
    with pytest.raises(router.HTTPException) as e:
        await router.set_embed_model("idx", router.EmbedModelUpdate(model_id="voyage-3"))
    assert e.value.status_code == 409
    assert model_env["events"] == ["acquire"] and model_env["meta"].embed_model == ""


@pytest.mark.asyncio
async def test_failed_schema_change_restores_the_previous_model(model_env, monkeypatch):
    model_env["meta"].embed_model = "ts/all-MiniLM-L12-v2"

    def typesense_down(idx, dim):
        raise ConnectionError("typesense unavailable")

    monkeypatch.setattr(router, "_match_empty_collection_dim", typesense_down)
    with pytest.raises(ConnectionError):
        await router.set_embed_model("idx", router.EmbedModelUpdate(model_id="voyage-3"))
    assert model_env["meta"].embed_model == "ts/all-MiniLM-L12-v2"
    assert model_env["events"] == ["acquire", ("saved", "voyage-3"),
                                   ("saved", "ts/all-MiniLM-L12-v2"), "release"]


def _client_whose_retrieve(exc):
    from unittest.mock import MagicMock
    col = MagicMock()
    col.retrieve.side_effect = exc
    client = MagicMock()
    client.collections.__getitem__.return_value = col
    return client, col


@pytest.mark.parametrize("exc", [
    ConnectionError("connection refused"),
    __import__("typesense").exceptions.ServiceUnavailable("503"),
    __import__("typesense").exceptions.ServerError("500"),
])
def test_schema_read_failure_is_not_a_no_op(monkeypatch, exc):
    """Through the real helpers: an outage must raise, not look like 'nothing to change'."""
    from isp.services.infra import typesense_client as tc
    client, col = _client_whose_retrieve(exc)
    monkeypatch.setattr(tc, "get_client", lambda: client)
    with pytest.raises(type(exc)):
        router._match_empty_collection_dim("idx", 1024)
    col.update.assert_not_called()


def test_missing_collection_is_a_no_op(monkeypatch):
    import typesense
    from isp.services.infra import typesense_client as tc
    client, col = _client_whose_retrieve(typesense.exceptions.ObjectNotFound("404"))
    monkeypatch.setattr(tc, "get_client", lambda: client)
    router._match_empty_collection_dim("idx", 1024)
    col.update.assert_not_called()


@pytest.mark.asyncio
async def test_typesense_outage_rolls_back_the_model(model_env, monkeypatch):
    """End to end through collection_vec_dim: the saved model goes back to the old one."""
    from isp.services.infra import typesense_client as tc
    model_env["meta"].embed_model = "ts/all-MiniLM-L12-v2"
    monkeypatch.setattr(router, "_match_empty_collection_dim", _REAL_MATCH)
    client, _ = _client_whose_retrieve(ConnectionError("connection refused"))
    monkeypatch.setattr(tc, "get_client", lambda: client)
    with pytest.raises(ConnectionError):
        await router.set_embed_model("idx", router.EmbedModelUpdate(model_id="voyage-3"))
    assert model_env["meta"].embed_model == "ts/all-MiniLM-L12-v2"
    assert model_env["events"][-2:] == [("saved", "ts/all-MiniLM-L12-v2"), "release"]


# ── set_collection_vec_dim keeps the rest of the collection ───────────────────────────

def test_set_collection_vec_dim_swaps_only_the_vec_field(monkeypatch):
    from unittest.mock import MagicMock
    from isp.services.infra import typesense_client as tc
    col = MagicMock()
    col.retrieve.return_value = {"fields": [
        {"name": "brand", "type": "string", "facet": True},
        {"name": "vec", "type": "float[]", "num_dim": 384, "optional": True,
         "vec_dist": "cosine", "hnsw_params": {"M": 16, "ef_construction": 200}},
    ]}
    client = MagicMock()
    client.collections.__getitem__.return_value = col
    monkeypatch.setattr(tc, "get_client", lambda: client)
    tc.set_collection_vec_dim("idx", 1024)
    col.update.assert_called_once()
    fields = col.update.call_args.args[0]["fields"]
    assert fields[0] == {"name": "vec", "drop": True}
    assert fields[1]["num_dim"] == 1024 and fields[1]["vec_dist"] == "cosine"
    assert fields[1]["hnsw_params"] == {"M": 16, "ef_construction": 200}
    assert [f["name"] for f in fields] == ["vec", "vec"]      # brand facet untouched
    col.delete.assert_not_called()


@pytest.fixture
def sitemap_env(monkeypatch):
    env = {"written": 0}
    monkeypatch.setattr(router.ts, "create_collection", lambda *a, **k: None)
    monkeypatch.setattr(router.ts, "count_documents", lambda idx: env["written"])

    async def get_index(idx_id):
        return SimpleNamespace(embed_model="voyage-3", doc_count=0)

    async def nothing(*a, **k):
        return None

    async def no_plan(*a, **k):
        return None

    async def same(batch, exts):
        return batch

    async def crawl_batches(cfg, on_batch, **k):
        await on_batch([{"id": f"p{i}", "title": "t", "content": "c"} for i in range(3)])

    monkeypatch.setattr(router.index_service, "get_index", get_index)
    monkeypatch.setattr(router.index_service, "update_index", nothing)
    monkeypatch.setattr(router.index_service, "set_status", nothing)
    monkeypatch.setattr(router, "_chunking_plan", no_plan)
    monkeypatch.setattr(router, "_embed_in_place", nothing)
    monkeypatch.setattr(router, "_mark_chunked", nothing)
    monkeypatch.setattr(router, "apply_extensions", same)
    monkeypatch.setattr(router, "_upsert", lambda idx, batch, plan, **k: env["written"])
    monkeypatch.setattr(router.sitemap_connector, "crawl_batches", crawl_batches)
    return env


def _run(cfg_url="https://example.com/sitemap.xml"):
    s = SimpleNamespace(state="running", indexed=0, crawled=0, total=0, failed=0, retries=0, error="")
    cfg = router.SitemapConnectorConfig(url=cfg_url)
    return s, router._ingest_sitemap_batched("idx", {}, cfg, [], [], s)


@pytest.mark.asyncio
async def test_sitemap_ingest_that_writes_nothing_is_an_error(sitemap_env):
    s, job = _run()
    with pytest.raises(RuntimeError, match="None of the 3 crawled pages"):
        await job
    assert s.state != "done"


@pytest.mark.asyncio
async def test_sitemap_ingest_that_writes_pages_is_done(sitemap_env):
    sitemap_env["written"] = 3
    s, job = _run()
    await job
    assert s.state == "done" and s.indexed == 3


# ── the global dimension setter is still the one-argument function ───────────

def test_global_set_vec_dim_is_not_shadowed():
    """settings_service calls set_vec_dim(dim) at startup; a same-named per-index
    helper once replaced it and the API failed to start."""
    import inspect
    from isp.services.infra import typesense_client as tc
    assert list(inspect.signature(tc.set_vec_dim).parameters) == ["dim"]
    assert list(inspect.signature(tc.set_collection_vec_dim).parameters) == ["index_id", "dim"]
    before = tc._VEC_DIM
    try:
        tc.set_vec_dim(768)
        assert tc._VEC_DIM == 768
    finally:
        tc.set_vec_dim(before)
