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

from isp.services.domain import cart_service as carts
from isp.services.domain.cart_service import CartError, Priced
from isp.services.infra.cart_schema import CART_DDL

_DSN = os.environ.get("DATABASE_URL", "postgresql://isp:isp-dev-password@localhost:5432/isp")


@pytest.fixture
async def db(monkeypatch):
    schema = f"test_cart_{uuid.uuid4().hex[:10]}"
    try:
        admin = await asyncpg.connect(_DSN, timeout=2)
    except Exception as exc:                       # noqa: BLE001 — any failure means "no database here"
        pytest.skip(f"no Postgres: {exc}")
    await admin.execute(f"CREATE SCHEMA {schema}")
    pool = await asyncpg.create_pool(_DSN, min_size=2, max_size=6, server_settings={"search_path": schema})
    try:
        async with pool.acquire() as conn:
            # Same tables, minus the foreign key to `indexes` (not in this schema).
            await conn.execute(CART_DDL.replace("REFERENCES indexes(id) ON DELETE CASCADE", ""))

        async def get_pool():
            return pool
        monkeypatch.setattr(carts, "get_pool", get_pool)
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
