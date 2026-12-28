# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Cart pricing: prices come from the index through the page's card fields, never from the shopper."""
import json

import pytest

from isp.services.domain import cart_service as carts
from isp.services.domain.cart_service import CardFields, CartError, price_document, to_cents


@pytest.mark.parametrize("raw, cents", [
    (12.5, 1250), (19.99, 1999), ("12.50", 1250), ("$1,299.00", 129900), ([4.2, 9], 420), (0, 0), (7, 700),
])
def test_to_cents_reads_numbers_and_price_text(raw, cents):
    assert to_cents(raw) == cents


@pytest.mark.parametrize("raw", [None, "", "free", True, -3, []])
def test_to_cents_refuses_missing_or_negative_prices(raw):
    assert to_cents(raw) is None


def test_price_document_uses_the_card_fields_and_metadata():
    doc = {"id": "1", "display": "Phone X", "metadata": json.dumps({"price": {"amount": "799.00"}}),
           "pics": ["https://img.test/a.jpg"], "link": "https://shop.test/x", "currency": "usd"}
    p = price_document(doc, CardFields(price="price.amount", title="display", image="pics", url="link"))
    assert (p.unit_price_cents, p.currency, p.title, p.image, p.url) == (
        79900, "USD", "Phone X", "https://img.test/a.jpg", "https://shop.test/x")


def test_price_document_refuses_no_price_and_out_of_stock():
    with pytest.raises(CartError) as e:
        price_document({"title": "x"}, CardFields())
    assert e.value.status == 422
    with pytest.raises(CartError) as e:
        price_document({"title": "x", "price": 5, "in_stock": False}, CardFields())
    assert e.value.status == 409


def test_cart_ids_must_be_uuids():
    assert carts.valid_cart_id("6f1c2a52-5d1e-4c39-9f43-3f1f7a0f9a10")
    assert not carts.valid_cart_id("1 OR 1=1")


class _Conn:
    def __init__(self, row): self.row = row
    async def fetchrow(self, *_a): return self.row


class _Pool:
    def __init__(self, row): self.row = row
    def acquire(self):
        conn = _Conn(self.row)
        class _Ctx:
            async def __aenter__(self): return conn
            async def __aexit__(self, *a): return False
        return _Ctx()


async def _fields(monkeypatch, row, index_id):
    async def pool(): return _Pool(row)
    monkeypatch.setattr(carts, "get_pool", pool)
    return await carts._page_card_fields("page1", index_id)


async def test_index_page_card_fields_and_scope(monkeypatch):
    row = {"index_id": "abc", "pipeline_id": None,
           "config": json.dumps({"card": {"price_field": "cost", "title_field": "name", "image_field": "img"}})}
    assert await _fields(monkeypatch, row, "abc") == CardFields(price="cost", title="name", image="img", url="")
    with pytest.raises(CartError) as e:
        await _fields(monkeypatch, row, "other")            # not the page's index
    assert e.value.status == 422


async def test_unknown_page_is_refused(monkeypatch):
    with pytest.raises(CartError) as e:
        await _fields(monkeypatch, None, "abc")
    assert e.value.status == 404
