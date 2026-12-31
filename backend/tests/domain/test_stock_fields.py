# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Stock read from the usual field names, and used by the cart and checkout."""
import pytest

from isp.services.domain import stock_fields
from isp.services.domain.cart_service import CardFields, CartError, price_document
from isp.services.domain.stock_fields import IndexedStock


@pytest.mark.parametrize("doc, want", [
    ({"in_stock": False, "stock": 9}, IndexedStock(False)),
    ({"available": "true"}, IndexedStock(True)),
    ({"stock": 46, "availabilityStatus": "In Stock"}, IndexedStock(True, 46)),
    ({"stock": 0}, IndexedStock(False, 0)),
    ({"inventory_quantity": "5"}, IndexedStock(True, 5)),
    ({"availabilityStatus": "Out of Stock"}, IndexedStock(False)),
    ({"availabilityStatus": "Low Stock"}, IndexedStock(True)),
    ({"metadata": '{"stock": 3}'}, IndexedStock(True, 3)),
    ({"title": "x"}, IndexedStock()),
    ({"availabilityStatus": "call us"}, IndexedStock()),
])
def test_read(doc, want):
    assert stock_fields.read(doc) == want


def _doc(**stock):
    return {"title": "Glass", "price": 4.99, **stock}


def test_checkout_accepts_a_stock_count():
    priced = price_document(_doc(stock=46, availabilityStatus="In Stock"), CardFields(), require_stock=True)
    assert priced.available_qty == 46


def test_checkout_still_refuses_unknown_stock():
    with pytest.raises(CartError) as e:
        price_document(_doc(), CardFields(), require_stock=True)
    assert e.value.status == 409 and "confirm" in e.value.detail


def test_cart_treats_unknown_as_available_and_respects_counts():
    assert price_document(_doc(), CardFields()).available_qty is None
    with pytest.raises(CartError, match="out of stock"):
        price_document(_doc(stock=0), CardFields())
    with pytest.raises(CartError, match="Only 2 available"):
        price_document(_doc(stock=2), CardFields(), quantity=3)
