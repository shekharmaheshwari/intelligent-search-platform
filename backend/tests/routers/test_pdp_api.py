# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Product page API over HTTP: admin config needs a login, the product route doesn't."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from isp.auth.middleware import AuthMiddleware
from isp.models import IndexMeta
from isp.routers import pdp
from isp.services.domain import pdp_service

DOCS = {
    "gp-1": {"id": "gp-1", "title": "Blue planter", "price": 24.99, "vec": [0.1],
             "metadata": '{"brand": "Terra", "supplier_cost": 11.2}'},
}
ON = {"enabled": True, "fields": [
    {"name": "title", "label": "Name", "enabled": True},
    {"name": "brand", "label": "Brand", "enabled": True},
    {"name": "supplier_cost", "label": "Cost", "enabled": False},
]}


def make_meta(cfg):
    return IndexMeta(id="abc", name="Garden", description="", created_at="2026-01-01", pdp_config=cfg)


@pytest.fixture
def store(monkeypatch):
    state = {"meta": make_meta(ON), "saved": None}

    async def resolve(ref):
        return state["meta"] if ref in ("abc", "garden") else None

    async def get_document(meta, doc_id):
        return DOCS.get(doc_id)

    async def sample(meta):
        return list(DOCS.values())

    async def set_cfg(idx_id, cfg):
        state["saved"] = cfg

    async def no_redis():
        return None

    monkeypatch.setattr(pdp, "_resolve_index", resolve)
    monkeypatch.setattr(pdp_service, "get_document", get_document)
    monkeypatch.setattr(pdp_service, "sample_documents", sample)
    monkeypatch.setattr(pdp_service.index_service, "set_pdp_config", set_cfg)
    monkeypatch.setattr(pdp.embedding_service, "_get_redis", no_redis)
    return state


@pytest.fixture
async def api(store, monkeypatch):
    monkeypatch.setattr("isp.auth.middleware.verify_token", lambda t: {"sub": "admin"})
    app = FastAPI()
    app.add_middleware(AuthMiddleware)
    app.include_router(pdp.router, prefix="/v1")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


AUTH = {"Authorization": "Bearer t"}


async def test_public_product_has_only_enabled_fields_and_no_login(api):
    r = await api.get("/v1/indexes/garden/products/gp-1")
    assert r.status_code == 200
    assert r.json() == {
        "index_id": "abc",
        "product": {"id": "gp-1", "title": "Blue planter", "brand": "Terra"},
        "labels": {"title": "Name", "brand": "Brand"},
    }


@pytest.mark.parametrize("path", [
    "/v1/indexes/nope/products/gp-1",       # unknown index
    "/v1/indexes/abc/products/missing",     # unknown product
])
async def test_unknown_index_or_product_is_404(api, path):
    assert (await api.get(path)).status_code == 404


async def test_pdp_off_is_404(api, store):
    store["meta"] = make_meta({**ON, "enabled": False})
    assert (await api.get("/v1/indexes/abc/products/gp-1")).status_code == 404


async def test_rate_limited_is_429(api, monkeypatch):
    async def limited(request):
        return True
    monkeypatch.setattr(pdp, "_rate_limited", limited)
    assert (await api.get("/v1/indexes/abc/products/gp-1")).status_code == 429


async def test_config_routes_need_a_login(api):
    assert (await api.get("/v1/indexes/abc/pdp-config")).status_code == 401
    assert (await api.put("/v1/indexes/abc/pdp-config", json={})).status_code == 401


async def test_get_config_lists_saved_and_discovered_fields(api):
    r = await api.get("/v1/indexes/abc/pdp-config", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    assert body["enabled"] is True and body["sample_id"] == "gp-1"
    assert [f["name"] for f in body["fields"]] == ["title", "brand", "supplier_cost", "price"]
    assert body["fields"][3]["enabled"] is False        # new field starts off once saved


async def test_put_config_saves_a_clean_copy(api, store):
    r = await api.put("/v1/indexes/abc/pdp-config", headers=AUTH, json={
        "enabled": True,
        "fields": [{"name": "price", "label": "", "enabled": True}, {"name": "vec", "enabled": True}],
    })
    assert r.status_code == 200
    assert store["saved"] == {"enabled": True, "fields": [{"name": "price", "label": "Price", "enabled": True}]}


def test_store_ids_are_accepted_but_control_characters_are_not():
    for ok in ("SKU 123", "SKU+123", "gid:shopify/Product/1", "Café-42", "a,b", "x && y"):
        assert pdp_service.valid_doc_id(ok), ok
    for bad in ("", ".", "..", "a\nb", "a\x00b", "x" * 513):
        assert not pdp_service.valid_doc_id(bad), repr(bad)


async def test_ids_with_spaces_plus_and_slashes_reach_the_handler(api, monkeypatch):
    seen = []

    async def get_document(meta, doc_id):
        seen.append(doc_id)
        return {"id": doc_id, "title": "T"}

    monkeypatch.setattr(pdp_service, "get_document", get_document)
    for raw, encoded in [("SKU 123", "SKU%20123"), ("SKU+123", "SKU%2B123"), ("a/b", "a/b"), ("Café", "Caf%C3%A9")]:
        r = await api.get(f"/v1/indexes/abc/products/{encoded}")
        assert r.status_code == 200, raw
        assert r.json()["product"]["id"] == raw
    assert seen == ["SKU 123", "SKU+123", "a/b", "Café"]


class FakeDocs:
    def __init__(self, store, log):
        self.store, self.log = store, log

    def __getitem__(self, doc_id):
        self.log.append(("retrieve", doc_id))
        store = self.store

        class One:
            def retrieve(self):
                if doc_id not in store:
                    import typesense.exceptions
                    raise typesense.exceptions.ObjectNotFound("nope")
                return store[doc_id]
        return One()

    def search(self, params):
        self.log.append(("search", params["filter_by"]))
        return {"hits": [{"document": {"id": "SKU 1,2", "title": "Ext"}}]}


class FakeClient:
    def __init__(self, store, log):
        docs = FakeDocs(store, log)

        class Coll:
            documents = docs

        class Colls(dict):
            def __getitem__(self, name):
                return Coll()
        self.collections = Colls()


def _meta(**kw):
    return IndexMeta(id="abc", name="G", description="", created_at="x", **kw)


async def test_isp_lookup_url_encodes_the_id(monkeypatch):
    log = []
    store = {"SKU%20%2B%2F1": {"id": "SKU +/1"}, "t%C3%AAte.chunk2": {"id": "x", "chunk_tail": True}}
    monkeypatch.setattr(pdp_service.ts, "get_client", lambda: FakeClient(store, log))
    assert await pdp_service.get_document(_meta(), "SKU +/1") == {"id": "SKU +/1"}
    assert log == [("retrieve", "SKU%20%2B%2F1")]
    assert await pdp_service.get_document(_meta(), "missing") is None
    assert await pdp_service.get_document(_meta(), "tête.chunk2") is None      # later chunk: not a product


async def test_external_lookup_quotes_the_id_and_keeps_the_source_scope(monkeypatch):
    log = []
    monkeypatch.setattr(pdp_service.ts, "get_client", lambda: FakeClient({}, log))
    meta = _meta(is_external=True, external_collection="shared", external_filter="brand:=acme")
    doc = await pdp_service.get_document(meta, "SKU 1,2 || id:*")
    assert doc == {"id": "SKU 1,2", "title": "Ext"}
    assert log == [("search", "id:=`SKU 1,2 || id:*` && (brand:=acme)")]


async def test_external_id_with_a_backtick_is_never_put_in_a_filter(monkeypatch):
    log = []
    monkeypatch.setattr(pdp_service.ts, "get_client", lambda: FakeClient({}, log))
    meta = _meta(is_external=True, external_collection="shared", external_filter="brand:=acme")
    assert await pdp_service.get_document(meta, "a` || id:*") is None
    assert log == []
