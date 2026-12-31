# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Pricing review fixes: currency resolved before conversion; explicit stock under 'block'."""
import pytest

from isp.services.domain.cart_service import CardFields, CartError, price_document
from isp.models.live_stock import LiveStockResult

F = CardFields(price="price", title="title", image="image", url="")


def test_default_currency_is_resolved_before_converting_to_minor_units():
    assert price_document({"price": 100, "title": "Tea"}, F, default_currency="JPY").unit_price_cents == 100
    assert price_document({"price": 1.5, "title": "Tea"}, F, default_currency="KWD").unit_price_cents == 1500
    assert price_document({"price": 1.5, "title": "Tea", "currency": "USD"}, F, default_currency="JPY").unit_price_cents == 150


def test_blocking_policy_needs_an_explicit_stock_answer():
    with pytest.raises(CartError):
        price_document({"price": 10, "title": "Tea"}, F, require_stock=True)          # no stock field at all
    assert price_document({"price": 10, "title": "Tea", "in_stock": True}, F, require_stock=True).unit_price_cents == 1000
    assert price_document({"price": 10, "title": "Tea"}, F).unit_price_cents == 1000   # 'allow' keeps the old default


def test_a_price_only_live_answer_does_not_confirm_stock():
    live = LiveStockResult(price_cents=1000)
    with pytest.raises(CartError):
        price_document({"price": 10, "title": "Tea"}, F, live, require_stock=True)
    ok = LiveStockResult(price_cents=1000, available=True)
    assert price_document({"price": 10, "title": "Tea"}, F, ok, require_stock=True).unit_price_cents == 1000
