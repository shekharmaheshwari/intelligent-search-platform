# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Pipeline image search and personalised search over HTTP, with fakes."""
from __future__ import annotations

import base64

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from isp.auth.middleware import AuthMiddleware
from isp.models import IndexMeta
from isp.routers import pipeline_image_search, pipelines
from isp.services.domain.pipeline.models import Pipeline, PipelineSettings, PipelineSource, SourceResult
from isp.services.domain.pipeline.service import PipelineService
from isp.services.infra import image_embedding
from isp.services.infra.pipeline.wiring import get_pipeline_service
from tests.services.domain.pipeline.fakes import FakeRepo, FakeSearcher

PIPE = Pipeline(id="p1", slug="shop", name="Shop", version="v1", settings=PipelineSettings(),
                sources=(PipelineSource("a", "A", 0), PipelineSource("b", "B", 1)))
READY = {"enabled": True, "last_run": {"state": "done", "model": "m"}}
IMAGE = "data:image/png;base64," + base64.b64encode(b"png").decode()


class ImageSearcher(FakeSearcher):
    async def search(self, index_id, q):
        self.calls.append((index_id, q))
        if q.image_vector is not None and index_id == "b":
            return SourceResult(index_id=index_id, skipped=True)
        return SourceResult(index_id=index_id, found=1, hits=(
            {"document": {"id": f"{index_id}-0"}, "vector_distance": 0.2},))


@pytest.fixture
def searcher():
    return ImageSearcher({"a": 1, "b": 1})


@pytest.fixture
async def api(searcher, monkeypatch):
    app = FastAPI()
    app.add_middleware(AuthMiddleware)
    app.include_router(pipelines.router, prefix="/v1")
    app.include_router(pipeline_image_search.router, prefix="/v1")
    app.dependency_overrides[get_pipeline_service] = lambda: PipelineService(FakeRepo(PIPE), searcher)
    monkeypatch.setattr(image_embedding, "get_image_model", lambda: "m")
    monkeypatch.setattr(image_embedding, "model_available", lambda m: True)

    async def embed(image, q, model):
        return [0.1, 0.2]

    async def not_limited(request):
        return False

    monkeypatch.setattr(image_embedding, "embed_query", embed)
    monkeypatch.setattr(pipeline_image_search, "_rate_limited", not_limited)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def test_image_search_is_public_and_embeds_once(api, searcher):
    res = await api.post("/v1/pipelines/shop/search/image/public", json={"image": IMAGE, "tab": "all"})
    assert res.status_code == 200, res.text
    body = res.json()
    assert [h["_source"] for h in body["hits"]] == ["a"]
    assert {t["key"]: t["found"] for t in body["tabs"]} == {"all": 1, "a": 1, "b": 0}
    assert all(q.image_vector == (0.1, 0.2) for _, q in searcher.calls)


async def test_image_search_needs_image_or_text(api):
    res = await api.post("/v1/pipelines/shop/search/image/public", json={})
    assert res.status_code == 400


async def test_image_search_unknown_pipeline_is_404(api):
    res = await api.post("/v1/pipelines/nope/search/image/public", json={"image": IMAGE})
    assert res.status_code == 404


async def test_image_search_rate_limited(api, monkeypatch):
    async def limited(request):
        return True
    monkeypatch.setattr(pipeline_image_search, "_rate_limited", limited)
    res = await api.post("/v1/pipelines/shop/search/image/public", json={"image": IMAGE})
    assert res.status_code == 429


async def test_availability_lists_ready_sources(api, monkeypatch):
    metas = {"a": IndexMeta(id="a", name="a", description="", created_at="x", image_search=READY),
             "b": IndexMeta(id="b", name="b", description="", created_at="x")}

    async def get_index(index_id):
        return metas.get(index_id)

    monkeypatch.setattr(pipeline_image_search.index_service, "get_index", get_index)
    res = await api.get("/v1/pipelines/shop/search/image/public")
    assert res.status_code == 200
    assert res.json() == {"enabled": True, "sources": ["a"]}


async def test_text_search_passes_action_history(api, searcher):
    history = [{"type": "view", "item_id": "a-0", "category": "phones", "color": "red"}]
    res = await api.post("/v1/pipelines/shop/search/public",
                         json={"q": "", "tab": "all", "action_history": history})
    assert res.status_code == 200, res.text
    (_, q), *_ = searcher.calls
    assert q.action_history[0]["category"] == "phones" and q.action_history[0]["color"] == "red"


async def test_action_history_is_capped(api):
    res = await api.post("/v1/pipelines/shop/search/public",
                         json={"q": "", "action_history": [{"type": "view"}] * 51})
    assert res.status_code == 422
