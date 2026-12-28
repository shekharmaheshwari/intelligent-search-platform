# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""/v1/indexes/{id}/live-stock: admin only, validates the URL, and the test lookup reports errors."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from isp.auth.jwt_utils import create_token
from isp.auth.middleware import AuthMiddleware
from isp.models import IndexMeta
from isp.models.live_stock import LiveStockConfig, LiveStockResult
from isp.routers import live_stock as router_mod
from isp.services.infra.live_stock.lookup import LiveStockUnavailable


def _client(monkeypatch, cfg=LiveStockConfig(source="rest", url="https://inv.test/{id}"), outcome=None):
    meta = IndexMeta(id="abc123", name="Plants", description="", created_at="2026-12-27T00:00:00Z")
    saved: list = []

    async def resolve(_id): return meta
    async def get_public(_id): return {"source": "none"}
    async def save(_id, body): saved.append(body); return {"source": body.source}
    async def get_config(_id): return cfg
    async def fetch(_idx, _doc): return meta, {"id": "p1"}
    async def look(*_a, **_k):
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(router_mod, "_resolve_index", resolve)
    monkeypatch.setattr(router_mod.store, "get_public", get_public)
    monkeypatch.setattr(router_mod.store, "save", save)
    monkeypatch.setattr(router_mod.store, "get_config", get_config)
    monkeypatch.setattr(router_mod.cart_service, "fetch_document", fetch)
    monkeypatch.setattr(router_mod, "lookup", look)
    app = FastAPI()
    app.add_middleware(AuthMiddleware)
    app.include_router(router_mod.router, prefix="/v1")
    client = TestClient(app)
    client.headers["Authorization"] = f"Bearer {create_token('pytest@example.com', 'pytest')}"
    return client, saved


def test_needs_admin_login(monkeypatch):
    client, _ = _client(monkeypatch)
    del client.headers["Authorization"]
    assert client.get("/v1/indexes/abc123/live-stock").status_code == 401


def test_save_checks_the_url(monkeypatch):
    client, saved = _client(monkeypatch)
    assert client.put("/v1/indexes/abc123/live-stock", json={"source": "rest", "url": "inv.test"}).status_code == 422
    r = client.put("/v1/indexes/abc123/live-stock", json={"source": "rest", "url": "https://inv.test/{id}"})
    assert r.status_code == 200 and saved[0].url == "https://inv.test/{id}"


def test_test_lookup_returns_the_result_or_the_error(monkeypatch):
    client, _ = _client(monkeypatch, outcome=LiveStockResult(available=True, quantity=2, price_cents=999))
    r = client.post("/v1/indexes/abc123/live-stock/test", json={"doc_id": "p1"}).json()
    assert r["ok"] and r["result"]["quantity"] == 2
    client, _ = _client(monkeypatch, outcome=LiveStockUnavailable("No answer within 1.5s"))
    assert client.post("/v1/indexes/abc123/live-stock/test", json={"doc_id": "p1"}).json() == {
        "ok": False, "error": "No answer within 1.5s"}
    client, _ = _client(monkeypatch, cfg=LiveStockConfig())
    assert client.post("/v1/indexes/abc123/live-stock/test", json={"doc_id": "p1"}).json()["ok"] is False
