# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Fields marked Chat on an index's Fields tab reach the model.

The bug: the Chat flag was saved in field_config but nothing read it, so the
model saw only title and content. On an index without a chatContent extension
"Which perfumes are under $100?" got "we don't have pricing information" while
every product card showed a price.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from isp.services.infra import typesense_client as ts
from isp.services.infra.chat import retrieval as rt
from isp.services.infra.chat.query_filters import extract_price_filter

_PERFUME = {
    "id": "p1", "title": "Dior J'adore", "content": "A floral fragrance.",
    "price": 89.99, "rating": 3.8, "tags": ["fragrances", "perfumes"],
    "metadata": json.dumps({"price": 89.99, "warranty": "1 year"}),
}


def test_chat_fields_are_added_to_the_context_block():
    _, block = rt._hit_to_card_and_block({"document": _PERFUME}, 1, ["price", "rating", "tags"])
    assert "\n  price: 89.99" in block
    assert "\n  rating: 3.8" in block
    assert "\n  tags: fragrances, perfumes" in block


def test_a_field_only_in_metadata_is_still_found():
    _, block = rt._hit_to_card_and_block({"document": _PERFUME}, 1, ["warranty"])
    assert "warranty: 1 year" in block


def test_empty_and_missing_values_are_left_out():
    doc = {**_PERFUME, "brand": "", "stock": None, "colors": []}
    _, block = rt._hit_to_card_and_block({"document": doc}, 1, ["brand", "stock", "colors", "absent"])
    assert block == "1. Dior J'adore\n  A floral fragrance."


def test_chat_fields_share_one_budget_per_result():
    fields = {f"f{i}": "y" * 290 for i in range(20)}
    _, block = rt._hit_to_card_and_block({"document": {**_PERFUME, **fields}}, 1, list(fields))
    added = block.split("\n", 2)[-1]
    assert len(added) <= rt._CHAT_FIELDS_MAX
    assert "f0: " in block and "f19: " not in block   # operator order kept, tail dropped


def test_large_lists_and_dicts_are_not_serialised_in_full():
    big_list = [f"tag{i}" for i in range(100_000)]
    big_dict = {f"k{i}": i for i in range(100_000)}
    assert len(rt._chat_value(big_list)) <= rt._CHAT_VALUE_MAX + 1
    assert len(rt._chat_value(big_dict)) <= rt._CHAT_VALUE_MAX + 1
    assert rt._chat_value(["a", "", None, "b"]) == "a, b"


def test_nested_chat_values_keep_their_facts():
    value = {"sizes": ["S", "M"], "dimensions": {"width": 10}}
    assert rt._chat_value(value) == "sizes: [S, M], dimensions: {width: 10}"
    assert rt._chat_value([["red", "blue"], {"qty": 2}]) == "[red, blue], {qty: 2}"


def test_one_huge_nested_entry_is_cut_at_the_budget():
    assert len(rt._chat_value(["x" * 5_000_000])) <= rt._CHAT_VALUE_MAX + 1
    assert len(rt._chat_value({"notes": ["y" * 5_000_000]})) <= rt._CHAT_VALUE_MAX + 1


def test_deep_nesting_stops_with_an_ellipsis():
    assert rt._chat_value({"a": {"b": {"c": {"d": 1}}}}) == "a: {b: {c: …}}"


def test_long_values_are_truncated():
    doc = {**_PERFUME, "notes": "x" * 1000}
    _, block = rt._hit_to_card_and_block({"document": doc}, 1, ["notes"])
    assert block.endswith("x" * rt._CHAT_VALUE_MAX + "…")


def test_no_chat_fields_leaves_the_block_unchanged():
    _, block = rt._hit_to_card_and_block({"document": _PERFUME}, 1)
    assert block == "1. Dior J'adore\n  A floral fragrance."


async def test_settings_read_the_chat_flag_from_field_config(monkeypatch):
    meta = SimpleNamespace(chunking={}, field_config=[
        {"name": "price", "chat": True},
        {"name": "brand", "chat": False},
        {"name": "rating"},
        {"name": "title", "chat": True},       # already in every block
        {"name": "ingredients", "chat": True},
    ])

    async def get_index(_id):
        return meta
    monkeypatch.setattr(rt.index_service, "get_index", get_index)
    assert await rt._index_chat_settings("idx") == (False, ["price", "ingredients"])


async def test_settings_survive_a_missing_index(monkeypatch):
    async def get_index(_id):
        return None
    monkeypatch.setattr(rt.index_service, "get_index", get_index)
    assert await rt._index_chat_settings("idx") == (False, [])


async def test_sorted_search_context_carries_the_price(monkeypatch):
    """End to end through one retrieval path: the string the model gets has the price."""
    async def settings(_id):
        return False, ["price"]
    monkeypatch.setattr(rt, "_index_chat_settings", settings)
    client = SimpleNamespace(multi_search=SimpleNamespace(
        perform=lambda *_: {"results": [{"hits": [{"document": _PERFUME}]}]}))
    monkeypatch.setattr(ts, "get_client", lambda: client)

    _, context = await rt.search_context_sorted("perfume", "idx", "price", "asc")
    assert "price: 89.99" in context


@pytest.mark.parametrize("query", [
    "Suggest an easy Italian dinner under 30 minutes",
    "recipes under 500 calories",
    "dishes that take less than 2 hours",
    "a bag under 2 kg",
    "phones with more than 4.5 stars",
    "discount over 10%",
    "dinner under 30.5 minutes",
    "a cable under 30 meters",
    "hikes under 10 km",
    "cars that do more than 30 mph",
    "books under 300 pages",
])
def test_non_money_quantities_are_not_prices(query):
    assert extract_price_filter(query) is None


@pytest.mark.parametrize("query, expected", [
    ("Which perfumes are under $100?", "price:<100"),
    ("perfumes under 100", "price:<100"),
    ("phones over $500.50", "price:>500.50"),
    ("between 20 and 30 dollars", "price:>=20 && price:<=30"),
    # sentence punctuation after the amount must not disable the filter
    ("perfumes under $100.", "price:<100"),
    ("perfumes under 100.", "price:<100"),
    ("phones over $500.50.", "price:>500.50"),
    ("perfumes under $100, please", "price:<100"),
    ("between 20 and 30.", "price:>=20 && price:<=30"),
])
def test_money_amounts_are_still_prices(query, expected):
    assert extract_price_filter(query) == expected
