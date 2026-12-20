# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Shopify connector: store URLs, product mapping, storefront and Admin API paging, errors."""

import json

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from isp.models import ConnectorConfig, IndexMeta, ShopifyConnectorConfig
from isp.routers import indexes as idx_router
from isp.routers import shopify_connector as router_mod
from isp.services.infra import document_connectors
from isp.services.infra import shopify as sc
from isp.services.infra.shopify import client as shopify_client

STORE = "demo.myshopify.com"


def storefront_product(i, price="20.00", available=True, **over):
    p = {
        "id": 1000 + i, "title": f"Tee {i}", "handle": f"tee-{i}",
        "body_html": "<p>Soft <b>cotton</b> &amp; stretch.</p><ul><li>Slim fit</li></ul>",
        "vendor": "Acme", "product_type": "T-Shirts", "tags": ["summer", "cotton"],
        "created_at": "2026-01-02T03:04:05Z", "updated_at": "2026-02-03T04:05:06Z",
        "variants": [
            {"price": price, "compare_at_price": "30.00", "available": available, "sku": f"TEE-{i}-S"},
            {"price": "25.00", "compare_at_price": None, "available": False, "sku": f"TEE-{i}-M"},
        ],
        "images": [{"src": f"https://cdn.test/tee{i}.jpg"}, {"src": f"https://cdn.test/tee{i}b.jpg"}],
        "options": [{"name": "Size", "values": ["S", "M"]}, {"name": "Colour", "values": ["Black"]},
                    {"name": "Title", "values": ["Default Title"]}],
    }
    p.update(over)
    return p


def admin_node(i):
    return {
        "legacyResourceId": str(2000 + i), "title": f"Mug {i}", "handle": f"mug-{i}",
        "descriptionHtml": "<p>Holds coffee</p>", "vendor": "Acme", "productType": "Mugs",
        "tags": ["kitchen"], "createdAt": "2026-03-01T00:00:00Z", "updatedAt": "2026-03-02T00:00:00Z",
        "publishedAt": None, "onlineStoreUrl": f"https://shop.test/products/mug-{i}",
        "options": [{"name": "Color", "optionValues": [{"name": "Red"}, {"name": "Blue"}]}],
        "media": {"nodes": [{"image": {"url": f"https://cdn.test/mug{i}.jpg"}}, {}]},
        "variants": {"nodes": [{"price": "12.50", "compareAtPrice": "15.00", "sku": f"MUG-{i}",
                                "availableForSale": True}]},
        "priceRangeV2": {"minVariantPrice": {"currencyCode": "USD"}},
    }


class Store:
    """Fake Shopify store; records requests."""

    def __init__(self, products=None, nodes=None, storefront_status=200, token="shpat_test", throttle_once=False):
        self.products = products or []
        self.nodes = nodes or []
        self.storefront_status = storefront_status
        self.token = token
        self.throttle_once = throttle_once
        self.more_variants: dict[str, list[dict]] = {}       # product gid → variants after the first 25
        self.requests: list[httpx.Request] = []

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.path == "/products.json":
            if self.storefront_status != 200:
                return httpx.Response(self.storefront_status)
            page, limit = int(request.url.params["page"]), int(request.url.params["limit"])
            return httpx.Response(200, json={"products": self.products[(page - 1) * limit: page * limit]})
        if request.url.path.endswith("/graphql.json"):
            if request.headers.get("x-shopify-access-token") != self.token:
                return httpx.Response(401, json={"errors": "Invalid API key or access token"})
            if self.throttle_once:
                self.throttle_once = False
                return httpx.Response(200, json={"errors": [{"message": "Throttled",
                                                             "extensions": {"code": "THROTTLED"}}]})
            payload = json.loads(request.content)
            v = payload["variables"]
            if "product(id:" in payload["query"]:                # remaining variants of one product
                rest = self.more_variants[v["id"]]
                start = int(v["after"])
                chunk = rest[start - 25: start - 25 + 100]
                end = start + len(chunk)
                return httpx.Response(200, json={"data": {"product": {"variants": {
                    "nodes": chunk, "pageInfo": {"hasNextPage": end - 25 < len(rest), "endCursor": str(end)}}}}})
            start = int(v["after"] or 0)
            chunk = self.nodes[start:start + v["first"]]
            end = start + len(chunk)
            return httpx.Response(200, json={"data": {"products": {
                "nodes": chunk, "pageInfo": {"hasNextPage": end < len(self.nodes), "endCursor": str(end)}}}})
        return httpx.Response(404)


@pytest.fixture
def use_store(monkeypatch):
    real = httpx.AsyncClient

    async def no_sleep(_s):
        return None

    monkeypatch.setattr(shopify_client, "sleep", no_sleep)

    def install(store):
        monkeypatch.setattr(shopify_client, "new_client", lambda: real(transport=httpx.MockTransport(store)))
        return store

    return install


# ── Store URL ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("given, host", [
    ("demo", STORE), ("demo.myshopify.com", STORE), ("https://demo.myshopify.com/", STORE),
    ("https://Shop.Example.com/collections/all", "shop.example.com"), ("shop.example.com/products", "shop.example.com"),
])
def test_store_host(given, host):
    assert sc.store_host(given) == host


@pytest.mark.parametrize("bad", ["", "   ", "https://"])
def test_store_host_rejects_empty(bad):
    with pytest.raises(ValueError):
        sc.store_host(bad)


# ── Mapping ──────────────────────────────────────────────────────────────────

def test_storefront_product_maps_to_card_fields():
    d = sc.to_document(storefront_product(1), STORE)
    assert d["id"] == "1001" and d["title"] == "Tee 1" and d["source_type"] == "shopify"
    assert d["content"] == "Soft cotton & stretch. Slim fit"
    assert d["url"] == "https://demo.myshopify.com/products/tee-1"
    assert d["price"] == 20.0 and isinstance(d["price"], float)
    assert d["compare_at_price"] == 30.0
    assert d["images"] == ["https://cdn.test/tee1.jpg", "https://cdn.test/tee1b.jpg"]
    assert d["image"] == "https://cdn.test/tee1.jpg"
    assert d["vendor"] == "Acme" and d["product_type"] == "T-Shirts" and d["tags"] == ["summer", "cotton"]
    assert d["available"] is True and d["skus"] == ["TEE-1-S", "TEE-1-M"]
    assert d["size"] == ["S", "M"] and d["colour"] == ["Black"]
    assert "title_" not in d and d["title"] == "Tee 1"          # "Title: Default Title" option ignored
    assert d["created_at"] == "2026-01-02T03:04:05Z"


def test_admin_node_maps_to_the_same_fields():
    d = sc.to_document(admin_node(1), STORE)
    assert d["id"] == "2001" and d["content"] == "Holds coffee"
    assert d["url"] == "https://shop.test/products/mug-1"
    assert d["price"] == 12.5 and d["compare_at_price"] == 15.0 and d["currency"] == "USD"
    assert d["images"] == ["https://cdn.test/mug1.jpg"] and d["color"] == ["Red", "Blue"]
    assert d["product_type"] == "Mugs" and d["available"] is True
    assert d["updated_at"] == "2026-03-02T00:00:00Z" and "published_at" not in d


def test_mapping_edge_cases():
    assert sc.to_document({"id": 1, "title": "  "}, STORE) is None
    d = sc.to_document(storefront_product(2, tags="a, b ,", variants=[], product_type=None,
                                          options=[{"name": "Price", "values": ["x"]}]), STORE)
    assert d["tags"] == ["a", "b"] and "price" not in d and d["product_type"] == ""
    assert d["option_price"] == ["x"]                             # option named like a core field


def test_documents_survive_isp_schema_with_filterable_fields():
    out = idx_router._ensure_isp_schema([sc.to_document(storefront_product(1), STORE)])[0]
    assert out["source_type"] == "shopify" and out["price"] == 20.0
    assert out["tags"] == ["summer", "cotton"] and out["size"] == ["S", "M"] and out["available"] is True


# ── Fetching ─────────────────────────────────────────────────────────────────

async def test_storefront_pages_through_every_product(use_store):
    store = use_store(Store(products=[storefront_product(i) for i in range(260)]))
    docs = await sc.fetch_and_parse(ShopifyConnectorConfig(store_url="demo"))
    assert len(docs) == 260
    assert [r.url.params["page"] for r in store.requests] == ["1", "2"]
    assert all("x-shopify-access-token" not in r.headers for r in store.requests)


async def test_max_products_and_sold_out_filter(use_store):
    products = [storefront_product(i, available=i % 2 == 0) for i in range(300)]
    store = use_store(Store(products=products))
    docs = await sc.fetch_and_parse(ShopifyConnectorConfig(store_url="demo", max_products=10))
    assert len(docs) == 10 and len(store.requests) == 1
    docs = await sc.fetch_and_parse(ShopifyConnectorConfig(store_url="demo", include_unavailable=False))
    assert len(docs) == 150 and all(d["available"] for d in docs)


async def test_storefront_hidden_asks_for_a_token(use_store):
    use_store(Store(storefront_status=404))
    with pytest.raises(ValueError, match="access token"):
        await sc.fetch_and_parse(ShopifyConnectorConfig(store_url="demo"))


async def test_admin_api_pages_with_cursor_and_retries_when_throttled(use_store):
    store = use_store(Store(nodes=[admin_node(i) for i in range(45)], throttle_once=True))
    docs = await sc.fetch_and_parse(ShopifyConnectorConfig(store_url="demo", access_token="shpat_test"))
    assert len(docs) == 45 and docs[0]["title"] == "Mug 0"
    gql = [r for r in store.requests if r.url.path.endswith("graphql.json")]
    assert gql[0].url.path == "/admin/api/2026-10/graphql.json"
    assert len(gql) == 4                                          # 1 throttled + 3 pages of 20
    assert json.loads(gql[-1].content)["variables"]["query"] == "status:active"


async def test_admin_api_rejected_token(use_store):
    use_store(Store(nodes=[admin_node(1)]))
    with pytest.raises(ValueError, match="read_products"):
        await sc.fetch_and_parse(ShopifyConnectorConfig(store_url="demo", access_token="wrong"))


async def test_rate_limited_storefront_is_retried(use_store):
    calls = {"n": 0}
    inner = Store(products=[storefront_product(1)])

    async def flaky(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"retry-after": "1"})
        return await inner(request)

    use_store(flaky)
    assert len(await sc.fetch_and_parse(ShopifyConnectorConfig(store_url="demo"))) == 1


# ── Wiring ───────────────────────────────────────────────────────────────────

def test_rebuild_accepts_a_shopify_config():
    cfg = TypeAdapter(ConnectorConfig).validate_python({"type": "shopify", "store_url": "demo"})
    assert isinstance(cfg, ShopifyConnectorConfig)
    rest = TypeAdapter(ConnectorConfig).validate_python({"type": "rest", "url": "https://api.test"})
    assert rest.type == "rest"


async def test_document_connectors_dispatch(use_store):
    use_store(Store(products=[storefront_product(1)]))
    assert "shopify" in document_connectors.TYPES
    docs = await document_connectors.fetch_docs("shopify", {"store_url": "demo"})
    assert docs[0]["title"] == "Tee 1"


def test_ingest_endpoint_saves_connector_and_queues(monkeypatch):
    meta = IndexMeta(id="abc123", name="Shop", description="", created_at="2026-12-19T00:00:00Z", connectors=[{"type": "shopify", "store_url": "old",
                                                             "static_fields": {"brand": "Acme"}}])
    saved, queued = [], []

    async def resolve(_id):
        return meta

    async def get_status(_id):
        return None

    async def update_index(m):
        saved.append(list(m.connectors))

    async def set_status(_s):
        return None

    async def run_ingest(idx, cfg):
        queued.append((idx, cfg))

    monkeypatch.setattr(idx_router, "_resolve_index", resolve)
    monkeypatch.setattr(idx_router, "_run_ingest", run_ingest)
    monkeypatch.setattr(router_mod.index_service, "get_status", get_status)
    monkeypatch.setattr(router_mod.index_service, "update_index", update_index)
    monkeypatch.setattr(router_mod.index_service, "set_status", set_status)
    app = FastAPI()
    app.include_router(router_mod.router, prefix="/v1")
    client = TestClient(app)

    r = client.post("/v1/indexes/abc123/ingest/shopify", json={"store_url": "https://demo.myshopify.com"})
    assert r.status_code == 200 and r.json()["state"] == "queued"
    assert saved[-1][0]["type"] == "shopify" and saved[-1][0]["static_fields"] == {"brand": "Acme"}
    assert queued[0][0] == "abc123" and queued[0][1]["store_url"] == "https://demo.myshopify.com"

    assert client.post("/v1/indexes/abc123/ingest/shopify", json={"store_url": "https://"}).status_code == 422


# ── Review fixes ─────────────────────────────────────────────────────────────

def variant(price, available, sku):
    return {"price": price, "compareAtPrice": None, "sku": sku, "availableForSale": available}


async def test_admin_reads_every_variant_not_just_the_first_25(use_store):
    """26th variant is cheaper and in stock: price and stock must come from all variants."""
    node = admin_node(1)
    node["id"] = "gid://shopify/Product/2001"
    first = [variant("100.00", False, f"V{i}") for i in range(25)]
    node["variants"] = {"nodes": first, "pageInfo": {"hasNextPage": True, "endCursor": "25"}}
    store = Store(nodes=[node])
    store.more_variants[node["id"]] = [variant("10.00", True, "V25")] + \
        [variant("100.00", False, f"V{i}") for i in range(26, 130)]
    use_store(store)
    d = (await sc.fetch_and_parse(ShopifyConnectorConfig(store_url="demo", access_token="shpat_test")))[0]
    assert d["price"] == 10.0 and d["available"] is True and d["in_stock"] is True
    assert len(d["skus"]) == 130
    variant_calls = [r for r in store.requests if b"product(id:" in r.content]
    assert len(variant_calls) == 2                               # 105 more variants = 2 pages of 100


def test_sold_out_products_are_marked_out_of_stock_for_cards():
    d = sc.to_document(storefront_product(1, available=False), STORE)
    assert d["in_stock"] is False and d["available"] is False
    out = idx_router._ensure_isp_schema([d])[0]
    assert out["in_stock"] is False


def _router_client(monkeypatch, meta):
    saved = []

    async def resolve(_id):
        return meta

    async def get_index(_id):
        return meta

    async def update_index(m):
        saved.append([dict(c) for c in m.connectors])

    monkeypatch.setattr(idx_router, "_resolve_index", resolve)
    monkeypatch.setattr(router_mod.index_service, "get_index", get_index)
    monkeypatch.setattr(router_mod.index_service, "update_index", update_index)
    app = FastAPI()
    app.include_router(router_mod.router, prefix="/v1")
    return TestClient(app), saved


def test_saving_the_form_keeps_static_mappings(monkeypatch):
    meta = IndexMeta(id="abc123", name="Shop", description="", created_at="2026-12-19T00:00:00Z",
                     connectors=[{"type": "shopify", "store_url": "demo", "static_fields": {"brand": "Acme"}}])
    client, saved = _router_client(monkeypatch, meta)
    form = {"type": "shopify", "store_url": "demo.myshopify.com", "access_token": "", "api_version": "2026-10",
            "max_products": 0, "include_unavailable": True, "include_drafts": False}
    assert client.post("/v1/indexes/abc123/connectors/shopify", json=form).status_code == 200
    assert saved[-1][0]["static_fields"] == {"brand": "Acme"}
    assert saved[-1][0]["store_url"] == "demo.myshopify.com"
    # Sending static_fields explicitly still replaces them.
    client.post("/v1/indexes/abc123/connectors/shopify", json={**form, "static_fields": {}})
    assert saved[-1][0]["static_fields"] == {}


async def test_max_products_stops_before_fetching_extra_variants(use_store):
    """Only the products kept under max_products get their remaining variants fetched."""
    store = Store()
    for i in range(20):
        node = admin_node(i)
        node["id"] = f"gid://shopify/Product/{2000 + i}"
        node["variants"] = {"nodes": [variant("5.00", True, f"S{i}")] * 25,
                            "pageInfo": {"hasNextPage": True, "endCursor": "25"}}
        store.nodes.append(node)
        store.more_variants[node["id"]] = [variant("4.00", True, f"T{i}")]
    use_store(store)
    docs = await sc.fetch_and_parse(ShopifyConnectorConfig(store_url="demo", access_token="shpat_test",
                                                           max_products=3))
    assert len(docs) == 3 and all(d["price"] == 4.0 for d in docs)
    assert len([r for r in store.requests if b"product(id:" in r.content]) == 3

