# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Regression tests for index-mapped price field and multi-currency filters (#25)."""

from unittest.mock import AsyncMock

import pytest

from isp.services.infra.chat import comparison, multi_intent, query_filters, service


@pytest.mark.parametrize(
    "query, field, expected",
    [
        ("shoes under €50", "price", "price:<50"),
        ("kurtas under ₹2000", "price", "price:<2000"),
        ("jackets between £20 and £40", "price", "price:>=20 && price:<=40"),
        ("watches over ¥5000", "price", "price:>5000"),
        ("items under 100", "sale_price", "sale_price:<100"),
        ("items between €20 and €30", "cost", "cost:>=20 && cost:<=30"),
        ("items over ₹500", "amount", "amount:>500"),
        # When an index has no price field, no price filter should be emitted.
        ("buildings under 30 floors", None, None),
        ("items under $100", None, None),
    ],
)
def test_extract_price_filter_field_and_currencies(query, field, expected):
    assert query_filters.extract_price_filter(query, field=field) == expected


@pytest.mark.parametrize(
    "query, stripped",
    [
        ("shoes under €50", "shoes"),
        ("kurtas under ₹2000", "kurtas"),
        ("jackets between £20 and £40", "jackets"),
        ("watches over ¥5000", "watches"),
    ],
)
def test_strip_price_phrase_handles_non_dollar_currencies(query, stripped):
    assert query_filters.strip_price_phrase(query) == stripped


@pytest.mark.asyncio
async def test_resolve_retrieval_params_uses_resolved_price_field_and_skips_when_none():
    sq, miq, filt, _ = await service._resolve_retrieval_params(
        "shoes under €50", [], allow_llm=False, price_field="sale_price",
    )
    assert sq == "shoes"
    assert miq == "shoes under €50"
    assert filt == "sale_price:<50"

    # Non-price index (price_field=None): no price filter and query text is preserved.
    sq2, miq2, filt2, _ = await service._resolve_retrieval_params(
        "buildings under 30 floors", [], allow_llm=False, price_field=None,
    )
    assert sq2 == "buildings under 30 floors"
    assert miq2 == "buildings under 30 floors"
    assert filt2 is None


def test_history_carryover_uses_price_field():
    history = [{"role": "user", "content": "show me boots under €80"}]
    assert (
        query_filters.resolve_retrieval_filter(
            "what about black ones", history, is_follow_up=True, price_field="cost",
        )
        == "cost:<80"
    )
    assert (
        query_filters.resolve_retrieval_filter(
            "what about black ones", history, is_follow_up=True, price_field=None,
        )
        is None
    )
    assert (
        query_filters.price_filter_for_smart(
            "what about black ones", history, price_field="cost",
        )
        == "cost:<80"
    )
    assert (
        query_filters.price_filter_for_smart(
            "what about black ones", history, price_field=None,
        )
        is None
    )


@pytest.mark.asyncio
async def test_retrieve_comparison_uses_index_price_field(monkeypatch):
    seen_filters = []

    async def fake_resolve(index_id, concept, cached_map):
        if concept == "price":
            return "sale_price"
        return None

    async def fake_search(side, index_id, query_by, query_by_weights, facet_query_by,
                          price_filter=None, boost_rules=None):
        seen_filters.append(price_filter)
        return [], ""

    monkeypatch.setattr(comparison.concept_resolution, "resolve_concept_field", fake_resolve)
    monkeypatch.setattr(comparison.retrieval, "search_context", fake_search)

    await comparison.retrieve_comparison(
        ("phone A under €500", "phone B over £600"), "idx", "title", None, None,
    )
    assert seen_filters == ["sale_price:<500", "sale_price:>600"]
