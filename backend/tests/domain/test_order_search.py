# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Order search: the pure WHERE builder, and (with a test database) the real query."""
from __future__ import annotations

from datetime import date

import pytest

from isp.models.order_search import OrderFilters
from isp.services.domain import checkout_service, order_search
from isp.services.domain.order_search import build_where
from tests.domain.test_checkout_flow import DSN, _cart, _paid, world  # noqa: F401  (fixture)


def test_no_filters_means_no_where():
    assert build_where(OrderFilters()) == ("", [])


def test_text_matches_order_payment_or_product_and_is_escaped():
    where, args = build_where(OrderFilters(q=" 50%_off "))
    assert args == ["%50\\%\\_off%"]
    assert "o.id ILIKE $1" in where and "provider_payment_id" in where and "l.title ILIKE $1" in where


def test_filters_combine_with_numbered_args():
    where, args = build_where(OrderFilters(q="x", status="paid", store_id="s1",
                                           since=date(2026, 1, 1), until=date(2026, 1, 31)))
    assert args == ["%x%", "s1", date(2026, 1, 1), date(2026, 2, 1)]       # until is inclusive
    assert "o.store_id = $2" in where and "o.created_at >= $3" in where and "o.created_at < $4" in where
    assert "o.payment_status = 'paid'" in where and "authorized" not in where


@pytest.mark.parametrize("status", ["pending", "authorized", "paid", "failed", "refunded", "review", "late"])
def test_every_status_has_a_condition(status):
    where, args = build_where(OrderFilters(status=status))
    assert where.startswith(" WHERE ") and args == []


def test_limit_is_capped():
    with pytest.raises(ValueError):
        OrderFilters(limit=500)


@pytest.mark.skipif(not DSN, reason="CHECKOUT_TEST_DATABASE_URL not set")
async def test_search_finds_by_status_text_store_and_pages(world):  # noqa: F811
    w = world
    paid_cart = await _cart(w, ("d1", 1))
    await checkout_service.start(paid_cart.id, w["ids"]["p1"], "key-search-1")
    sid = list(w["fake"].sessions.values())[-1]
    await _paid(w, sid, 1000)
    open_cart = await _cart(w, ("d2", 1))
    await checkout_service.start(open_cart.id, w["ids"]["p1"], "key-search-2")
    store = w["ids"]["s1"]

    every = await order_search.search_orders(OrderFilters(store_id=store))
    assert every.total == 2 and every.items[0].total == 2500                  # newest first
    assert [o.item_count for o in every.items] == [1, 1] and every.items[0].lines == []   # counted without lines
    paid = await order_search.search_orders(OrderFilters(store_id=store, status="paid"))
    assert [o.total for o in paid.items] == [1000] and paid.items[0].provider_payment_id == f"pi_{sid}"
    assert paid.items[0].provider_mode == "test"
    pending = await order_search.search_orders(OrderFilters(store_id=store, status="pending"))
    assert [o.total for o in pending.items] == [2500]
    by_product = await order_search.search_orders(OrderFilters(store_id=store, q="d1"))
    assert [o.total for o in by_product.items] == [1000]
    by_payment = await order_search.search_orders(OrderFilters(store_id=store, q=f"pi_{sid}"))
    assert by_payment.total == 1
    cheap_first = await order_search.search_orders(OrderFilters(store_id=store, sort="total_low", limit=1))
    assert cheap_first.total == 2 and [o.total for o in cheap_first.items] == [1000]
    page2 = await order_search.search_orders(OrderFilters(store_id=store, offset=1, limit=1))
    assert [o.total for o in page2.items] == [1000]
    other = await order_search.search_orders(OrderFilters(store_id=w["ids"]["s2"]))
    assert other.total == 0 and other.items == []
