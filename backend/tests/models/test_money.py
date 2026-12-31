# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Money in each currency's minor unit (JPY 0, USD 2, KWD 3 digits)."""
from __future__ import annotations

import pytest

from isp.models.money import exponent, is_known, rescale, to_minor
from isp.services.domain.cart_service import CardFields, price_document
from isp.models.live_stock import LiveStockResult


@pytest.mark.parametrize("value, currency, minor", [
    ("1,299.00", "USD", 129900), (12.5, "EUR", 1250), ("¥1500", "JPY", 1500),
    ("1500.4", "JPY", 1500), ("1.2345", "KWD", 1235), ("0.005", "USD", 1), ("19.99", "", 1999),
])
def test_to_minor_round_trips(value, currency, minor):
    assert to_minor(value, currency) == minor


@pytest.mark.parametrize("bad", [None, "", "free", True, -1, "-3", []])
def test_unusable_prices(bad):
    assert to_minor(bad, "USD") is None


def test_exponents_and_known_currencies():
    assert (exponent("jpy"), exponent("USD"), exponent("KWD"), exponent("")) == (0, 2, 3, 2)
    assert is_known("inr") and not is_known("XYZ") and not is_known("")


def test_rescale():
    assert rescale(150000, 2, 0) == 1500 and rescale(123, 2, 3) == 1230 and rescale(5, 2, 2) == 5


def test_documents_are_priced_in_their_currency_minor_unit():
    assert price_document({"price": "1500", "currency": "JPY"}, CardFields()).unit_price_cents == 1500
    assert price_document({"price": "1.234", "currency": "KWD"}, CardFields()).unit_price_cents == 1234
    live = LiveStockResult(available=True, quantity=3, price_cents=150000, currency="JPY")
    assert price_document({"price": "1"}, CardFields(), live).unit_price_cents == 1500
