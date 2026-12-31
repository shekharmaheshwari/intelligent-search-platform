# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Cart changes against a real Postgres: concurrent requests for one cart must not
lose quantities or skip checks. Runs in a throwaway schema that is dropped
afterwards. Skipped when no database is reachable (DATABASE_URL or local dev).
"""
import asyncio
import os
import uuid

import asyncpg
import pytest

from isp.config import settings
from isp.services.domain import cart_service as carts
from isp.services.domain import cart_store_scope
from isp.services.domain.cart_service import CartError, Priced
from isp.services.infra import store_migration
from isp.services.infra.cart_schema import CART_DDL
from isp.services.infra.store_schema import DEFAULT_STORE, STORE_DDL

_DSN = os.environ.get("DATABASE_URL", "postgresql://isp:isp-dev-password@localhost:5432/isp")


@pytest.fixture(params=[False, True], ids=["commerce-off", "commerce-on"])
async def db(monkeypatch, request):
    commerce = request.param
    monkeypatch.setattr(settings, "commerce_enabled", commerce)
    schema = f"test_cart_{uuid.uuid4().hex[:10]}"
    try:
        admin = await asyncpg.connect(_DSN, timeout=2)
    except Exception as exc:                       # noqa: BLE001 — any failure means "no database here"
        pytest.skip(f"no Postgres: {exc}")
    await admin.execute(f"CREATE SCHEMA {schema}")
    pool = await asyncpg.create_pool(_DSN, min_size=2, max_size=6, server_settings={"search_path": schema})
    try:
        async with pool.acquire() as conn:
            # Off: only the cart tables, as without commerce. On: plus store scope.
            await conn.execute("CREATE TABLE indexes (id VARCHAR(12) PRIMARY KEY);"
                               "CREATE TABLE search_pipelines (id TEXT PRIMARY KEY);")
            await conn.execute(CART_DDL)
            if commerce:
                await conn.execute(STORE_DDL)
                await store_migration.migrate(conn)
            await conn.execute("INSERT INTO indexes (id) VALUES ('idx')")

        async def get_pool():
            return pool

        async def page_store(page_id):
            return page_id, DEFAULT_STORE
        monkeypatch.setattr(carts, "get_pool", get_pool)
        monkeypatch.setattr(cart_store_scope, "_page_store", page_store)   # no site_pages here: every page is the default store
        yield pool
    finally:
        await pool.close()
        await admin.execute(f"DROP SCHEMA {schema} CASCADE")
        await admin.close()


def _price(monkeypatch, currency="USD", available=None, delay=0.05):
    async def price_item(page_id, index_id, doc_id, quantity=1):
        await asyncio.sleep(delay)                 # like a live stock call: lets requests overlap
        if available is not None and quantity > available:
            raise CartError(409, f"Only {available} available")
        return Priced(unit_price_cents=500, currency=currency, title=doc_id, image="", url="",
                      available_qty=available)
    monkeypatch.setattr(carts, "price_item", price_item)


async def test_concurrent_adds_keep_every_unit(db, monkeypatch):
    _price(monkeypatch)
    cart = await carts.create_cart()
    await asyncio.gather(*(carts.add_item(cart.id, "pg", "idx", "fern", 1) for _ in range(5)))
    final = await carts.get_cart(cart.id)
    assert [(i.doc_id, i.quantity) for i in final.items] == [("fern", 5)]


async def test_concurrent_adds_respect_live_stock(db, monkeypatch):
    _price(monkeypatch, available=3)
    cart = await carts.create_cart()
    results = await asyncio.gather(*(carts.add_item(cart.id, "pg", "idx", "fern", 1) for _ in range(5)),
                                   return_exceptions=True)
    refused = [r for r in results if isinstance(r, CartError)]
    assert len(refused) == 2 and all(r.detail.startswith("Only 3 available") for r in refused)
    assert (await carts.get_cart(cart.id)).item_count == 3


async def test_quantity_change_checks_currency(db, monkeypatch):
    _price(monkeypatch, currency="USD")
    cart = await carts.create_cart()
    await carts.add_item(cart.id, "pg", "idx", "fern", 1)
    await carts.add_item(cart.id, "pg", "idx", "pot", 1)
    _price(monkeypatch, currency="EUR")
    with pytest.raises(CartError) as e:
        await carts.set_quantity(cart.id, "idx", "fern", 2)
    assert e.value.status == 409 and "USD" in e.value.detail
    after = await carts.get_cart(cart.id)
    assert after.currency == "USD" and after.item_count == 2


async def test_a_single_line_may_change_currency(db, monkeypatch):
    _price(monkeypatch, currency="USD")
    cart = await carts.create_cart()
    await carts.add_item(cart.id, "pg", "idx", "fern", 1)
    _price(monkeypatch, currency="EUR")
    assert (await carts.set_quantity(cart.id, "idx", "fern", 2)).currency == "EUR"


async def test_carts_match_the_mode(db):
    """Off: no store columns exist and carts carry none. On: bound to the store, versioned."""
    cart = await carts.create_cart("pg")
    async with db.acquire() as conn:
        has_store = await conn.fetchval(
            "SELECT count(*) FROM information_schema.columns WHERE table_schema = current_schema() "
            "AND table_name = 'carts' AND column_name = 'store_id'")
    claimed = await carts.claim_cart(cart.id, "pg")
    if settings.commerce_enabled:
        assert has_store == 1 and cart.store_id == DEFAULT_STORE and claimed.carts == {DEFAULT_STORE: cart.id}
    else:
        assert has_store == 0 and cart.store_id == "" and claimed.cart.id == cart.id and claimed.carts == {}
