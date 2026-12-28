# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Live stock lookups: REST paths, Shopify's product endpoint, caching, failures, and secret storage."""
import json

import httpx
import pytest

from isp.models.live_stock import LiveStockConfig, LiveStockResult, LiveStockUpdate
from isp.services.domain.cart_service import CardFields, CartError, price_document, to_cents
from isp.services.infra import connector_secrets
from isp.services.infra.live_stock import lookup as live, store


@pytest.fixture(autouse=True)
def _fresh():
    live.clear_cache()
    yield
    live.clear_cache()


def _transport(monkeypatch, handler):
    seen: list[httpx.Request] = []

    def wrapped(request):
        seen.append(request)
        return handler(request)

    monkeypatch.setattr(live, "new_client",
                        lambda t: httpx.AsyncClient(transport=httpx.MockTransport(wrapped), timeout=t))
    return seen


REST = LiveStockConfig(source="rest", url="https://inv.test/items/{id}", headers={"X-Site": "us"},
                       auth={"type": "api_key", "key_name": "X-Key", "key_value": "k1"},
                       available_path="data.in_stock", quantity_path="data.qty",
                       price_path="data.price.amount", currency_path="data.price.currency")


async def test_rest_lookup_reads_the_configured_paths(monkeypatch):
    seen = _transport(monkeypatch, lambda r: httpx.Response(200, json={
        "data": {"in_stock": "true", "qty": 3, "price": {"amount": "19.99", "currency": "usd"}}}))
    out = await live.lookup("idx", "a/b 1", {}, REST, [], to_cents)
    assert (out.available, out.quantity, out.price_cents, out.currency) == (True, 3, 1999, "USD")
    assert seen[0].url.raw_path == b"/items/a%2Fb%201"                 # the id is escaped
    assert seen[0].headers["X-Key"] == "k1" and seen[0].headers["X-Site"] == "us"


async def test_quantity_alone_decides_availability_and_404_means_gone(monkeypatch):
    cfg = REST.model_copy(update={"available_path": ""})
    _transport(monkeypatch, lambda r: httpx.Response(200, json={"data": {"qty": 0}}))
    assert (await live.lookup("idx", "1", {}, cfg, [], to_cents)).available is False
    _transport(monkeypatch, lambda r: httpx.Response(404))
    assert (await live.lookup("idx", "2", {}, cfg, [], to_cents)).available is False


@pytest.mark.parametrize("handler, message", [
    (lambda r: httpx.Response(500), "HTTP 500"),
    (lambda r: httpx.Response(200, text="<html>"), "JSON"),
    (lambda r: httpx.Response(200, json={"other": 1}), "response paths"),
])
async def test_failures_raise_a_readable_error(monkeypatch, handler, message):
    _transport(monkeypatch, handler)
    with pytest.raises(live.LiveStockUnavailable, match=message):
        await live.lookup("idx", "1", {}, REST, [], to_cents)


async def test_answers_are_cached_per_item(monkeypatch):
    seen = _transport(monkeypatch, lambda r: httpx.Response(200, json={"data": {"qty": 5}}))
    for _ in range(3):
        await live.lookup("idx", "1", {}, REST, [], to_cents)
    assert len(seen) == 1
    await live.lookup("idx", "1", {}, REST, [], to_cents, use_cache=False)
    assert len(seen) == 2


async def test_none_source_means_use_the_index():
    assert await live.lookup("idx", "1", {}, LiveStockConfig(), [], to_cents) is None


async def test_shopify_uses_the_public_product_endpoint(monkeypatch):
    seen = _transport(monkeypatch, lambda r: httpx.Response(200, json={
        "available": True, "variants": [{"available": False, "price": 1500}, {"available": True, "price": 2500}]}))
    out = await live.lookup("idx", "42", {"handle": "fern", "currency": "USD"},
                            LiveStockConfig(source="shopify"), [{"type": "shopify", "store_url": "gg.myshopify.com"}],
                            to_cents)
    assert str(seen[0].url) == "https://gg.myshopify.com/products/fern.js"
    assert (out.available, out.price_cents, out.currency) == (True, 2500, "USD")   # cheapest in-stock variant


def test_live_values_win_and_quantity_is_capped():
    doc = {"price": 10, "in_stock": True}
    p = price_document(doc, CardFields(), LiveStockResult(available=True, quantity=3, price_cents=1250), quantity=3)
    assert p.unit_price_cents == 1250
    with pytest.raises(CartError, match="Only 3 available"):
        price_document(doc, CardFields(), LiveStockResult(available=True, quantity=3), quantity=4)
    with pytest.raises(CartError, match="out of stock"):
        price_document(doc, CardFields(), LiveStockResult(available=False))


class _Pool:
    """Just enough of asyncpg for ``store``: one saved row."""
    def __init__(self): self.row = None
    def acquire(self):
        pool = self
        class _Conn:
            async def fetchval(self, *_a): return pool.row
            async def execute(self, _sql, _idx, cfg): pool.row = cfg
        class _Ctx:
            async def __aenter__(self): return _Conn()
            async def __aexit__(self, *a): return False
        return _Ctx()


async def test_secrets_are_encrypted_kept_when_null_and_never_returned(monkeypatch):
    from cryptography.fernet import Fernet
    monkeypatch.setenv("CONNECTOR_SECRET_KEY", Fernet.generate_key().decode())
    connector_secrets.reset_key_cache()
    pool = _Pool()
    async def get_pool(): return pool
    monkeypatch.setattr(store, "get_pool", get_pool)

    body = LiveStockUpdate(source="rest", url="https://inv.test/{id}",
                           auth={"type": "api_key", "key_name": "X-Key", "key_value": "s3cret"})
    public = await store.save("idx", body)
    assert "s3cret" not in pool.row and "s3cret" not in json.dumps(public)
    assert public["auth"]["key_value"] == "" and public["auth"]["key_value_saved"] is True
    assert (await store.get_config("idx")).auth.key_value == "s3cret"

    keep = body.model_copy(update={"auth": {"type": "api_key", "key_name": "X-Key", "key_value": None}})
    await store.save("idx", keep)
    assert (await store.get_config("idx")).auth.key_value == "s3cret"

    clear = body.model_copy(update={"auth": {"type": "api_key", "key_name": "X-Key", "key_value": ""}})
    await store.save("idx", clear)
    assert (await store.get_config("idx")).auth.key_value == ""
    connector_secrets.reset_key_cache()


def test_cache_is_bounded_and_drops_expired(monkeypatch):
    monkeypatch.setattr(live, "MAX_CACHED", 3)
    clock = [100.0]
    monkeypatch.setattr(live.time, "monotonic", lambda: clock[0])
    for i in range(5):
        live._cache_put(("idx", str(i)), 10, LiveStockResult(quantity=i))
    assert list(live._cache) == [("idx", "2"), ("idx", "3"), ("idx", "4")]   # oldest evicted
    clock[0] = 200.0                                                         # all expired
    live._cache_put(("idx", "new"), 10, LiveStockResult(quantity=9))
    assert list(live._cache) == [("idx", "new")]
    assert live._cache_get(("idx", "new")).quantity == 9
