# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
/v1/pipelines over HTTP, in-process: the real router, schemas, error mapping
and auth middleware, with the PipelineService running on in-memory fakes.
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from isp.auth.jwt_utils import create_token
from isp.auth.middleware import AuthMiddleware
from isp.routers import pipelines
from isp.services.domain.pipeline.service import PipelineService
from isp.services.infra.pipeline.wiring import get_pipeline_service
from tests.services.domain.pipeline.fakes import FakeRepo, FakeSearcher

BODY = {
    "name": "Mobile Store", "slug": "mobile-store",
    "sources": [
        {"index_id": "phones", "label": "Phones", "position": 0, "card_mapping": {"title": "name"}},
        {"index_id": "acc", "label": "Accessories", "position": 1, "fixed_filter": {"brand": ["A"]}},
    ],
}


@pytest.fixture
def svc():
    return PipelineService(FakeRepo(), FakeSearcher({"phones": 3, "acc": 2}))


@pytest.fixture
async def api(svc):
    app = FastAPI()
    app.add_middleware(AuthMiddleware)
    app.include_router(pipelines.router, prefix="/v1")
    app.dependency_overrides[get_pipeline_service] = lambda: svc
    token = create_token("pytest@example.com", "pytest")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        c.admin = {"Authorization": f"Bearer {token}"}
        yield c


async def _create(api, **over) -> dict:
    res = await api.post("/v1/pipelines", json={**BODY, **over}, headers=api.admin)
    assert res.status_code == 201, res.text
    return res.json()


async def test_crud_round_trip(api):
    created = await _create(api)
    assert created["id"] and created["version"]
    assert [s["label"] for s in created["sources"]] == ["Phones", "Accessories"]

    got = await api.get("/v1/pipelines/mobile-store", headers=api.admin)
    assert got.json()["id"] == created["id"]

    res = await api.put(f"/v1/pipelines/{created['id']}", json={**BODY, "name": "Renamed"}, headers=api.admin)
    assert res.status_code == 200 and res.json()["name"] == "Renamed"
    assert res.json()["version"] != created["version"]

    listed = await api.get("/v1/pipelines", headers=api.admin)
    assert [p["slug"] for p in listed.json()] == ["mobile-store"]

    assert (await api.delete("/v1/pipelines/mobile-store", headers=api.admin)).status_code == 204
    assert (await api.get("/v1/pipelines/mobile-store", headers=api.admin)).status_code == 404


async def test_errors_map_to_status_codes(api):
    bad = await api.post("/v1/pipelines", json={**BODY, "slug": "Bad Slug", "name": " "}, headers=api.admin)
    assert bad.status_code == 422
    assert {"Name is required"} <= set(bad.json()["detail"]["errors"])
    long = await api.post("/v1/pipelines", json={**BODY, "name": "x" * 81}, headers=api.admin)
    assert long.status_code == 422
    gone = {**BODY, "sources": [{"index_id": "gone", "label": "Gone", "fixed_filter": {"brand": ["A"]}}]}
    missing = await api.post("/v1/pipelines", json=gone, headers=api.admin)
    assert missing.status_code == 422
    assert missing.json()["detail"]["errors"] == ["Unknown source index: gone"]

    await _create(api)
    assert (await api.post("/v1/pipelines", json=BODY, headers=api.admin)).status_code == 409
    assert (await api.put("/v1/pipelines/nope", json=BODY, headers=api.admin)).status_code == 404
    assert (await api.delete("/v1/pipelines/nope", headers=api.admin)).status_code == 404

    search = "/v1/pipelines/mobile-store/search/public"
    assert (await api.post(search, json={"q": "x", "tab": "nope"})).status_code == 400
    assert (await api.post(search, json={"q": "x", "page": 11})).status_code == 400
    assert (await api.post("/v1/pipelines/nope/search/public", json={"q": "x"})).status_code == 404
    assert (await api.post(search, json={"q": "x", "per_page": 51})).status_code == 422


async def test_search_returns_tabs_hits_and_cards(api):
    await _create(api)
    res = await api.post("/v1/pipelines/mobile-store/search/public", json={"q": "x", "per_page": 3})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["active_tab"] == "all"
    assert [(t["key"], t["found"]) for t in body["tabs"]] == [("all", 5), ("phones", 3), ("acc", 2)]
    assert [h["_source"] for h in body["hits"]] == ["phones", "acc", "phones"]
    assert body["hits"][0]["_card"]["title"] == "PHONES-0"
    assert body["max_page"] == 10                     # pages past this would be refused

    acc = (await api.post("/v1/pipelines/mobile-store/search/public", json={"q": "x", "tab": "acc"})).json()
    assert acc["active_tab"] == "acc" and {h["_source"] for h in acc["hits"]} == {"acc"}
    assert acc["max_page"] is None


async def test_public_view_lists_tabs_without_internal_settings(api):
    await _create(api)
    res = await api.get("/v1/pipelines/mobile-store/public")
    assert res.status_code == 200
    body = res.json()
    assert body["tabs"] == [{"key": "all", "label": "All", "card_mapping": {}},
                            {"key": "phones", "label": "Phones", "card_mapping": {"title": "name"}},
                            {"key": "acc", "label": "Accessories", "card_mapping": {}}]
    assert body["default_tab"] == "all"
    assert "sources" not in body and "settings" not in body


async def test_only_search_and_public_view_skip_auth(api):
    await _create(api)
    assert (await api.get("/v1/pipelines")).status_code == 401
    assert (await api.get("/v1/pipelines/mobile-store")).status_code == 401
    assert (await api.post("/v1/pipelines", json=BODY)).status_code == 401
    assert (await api.put("/v1/pipelines/mobile-store", json=BODY)).status_code == 401
    assert (await api.delete("/v1/pipelines/mobile-store")).status_code == 401
    assert (await api.get("/v1/pipelines/mobile-store/public")).status_code == 200
    assert (await api.post("/v1/pipelines/mobile-store/search/public", json={"q": "x"})).status_code == 200
    # the open paths are open only for their own method
    assert (await api.get("/v1/pipelines/mobile-store/search/public")).status_code == 401
    assert (await api.post("/v1/pipelines/mobile-store/public", json={})).status_code == 401
