# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""POST /indexes/{id}/ingest/shopify?full=true reads the whole store (drops the watermark first)."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from isp.models import IndexMeta
from isp.routers import indexes as idx_router
from isp.routers import shopify_connector as router_mod


def _client(monkeypatch, events: list):
    meta = IndexMeta(id="abc123", name="Shop", description="", created_at="2026-12-22T00:00:00Z",
                     connectors=[{"type": "shopify", "store_url": "demo.myshopify.com"}])

    async def resolve(_id):
        return meta

    async def nothing(*_a):
        return None

    async def clear(idx):
        events.append(("clear", idx))

    async def run_ingest(idx, _cfg):
        events.append(("ingest", idx))

    monkeypatch.setattr(idx_router, "_resolve_index", resolve)
    monkeypatch.setattr(idx_router, "_run_ingest", run_ingest)
    monkeypatch.setattr(router_mod.index_service, "get_status", nothing)
    monkeypatch.setattr(router_mod.index_service, "update_index", nothing)
    monkeypatch.setattr(router_mod.index_service, "set_status", nothing)
    monkeypatch.setattr(router_mod.shopify_sync, "clear", clear)
    app = FastAPI()
    app.include_router(router_mod.router, prefix="/v1")
    return TestClient(app)


def test_full_import_forgets_the_watermark_before_it_runs(monkeypatch):
    events: list = []
    r = _client(monkeypatch, events).post("/v1/indexes/abc123/ingest/shopify?full=true",
                                          json={"store_url": "demo.myshopify.com"})
    assert r.status_code == 200
    assert events == [("clear", "abc123"), ("ingest", "abc123")]


def test_plain_import_keeps_the_watermark(monkeypatch):
    events: list = []
    r = _client(monkeypatch, events).post("/v1/indexes/abc123/ingest/shopify",
                                          json={"store_url": "demo.myshopify.com"})
    assert r.status_code == 200
    assert events == [("ingest", "abc123")]
