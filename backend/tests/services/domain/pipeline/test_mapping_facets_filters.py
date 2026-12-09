# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Pure helpers: card mapping, shared facets, filter combination."""
import pytest

from isp.services.domain.pipeline.facets import shared_facets
from isp.services.domain.pipeline.filters import combine
from isp.services.domain.pipeline.mapping import card_for, resolve_path
from isp.services.domain.pipeline.models import CARD_ROLES, SourceResult

DOC = {"name": "Pad", "price": {"amount": 39}, "images": ["a.jpg", "b.jpg"],
       "variants": [{"sku": "S1"}], "title": "Fallback title", "url": "/p/1"}


@pytest.mark.parametrize("path,expected", [
    ("name", "Pad"), ("price.amount", 39), ("images[1]", "b.jpg"), ("variants[0].sku", "S1"),
    ("images[5]", None), ("missing.deep", None), ("price.amount.x", None), ("", None), ("a[b]", None),
])
def test_resolve_path(path, expected):
    assert resolve_path(DOC, path) == expected


def test_card_uses_mapping_and_falls_back_to_same_named_fields():
    card = card_for(DOC, {"title": "name", "price": "price.amount", "image": "images[0]"})
    assert set(card) == set(CARD_ROLES)
    assert (card["title"], card["price"], card["image"], card["url"], card["badge"]) ==            ("Pad", 39, "a.jpg", "/p/1", None)


def _facets(index_id, spec, error=None):
    return SourceResult(index_id=index_id, error=error, facet_counts=tuple(
        {"field_name": f, "counts": [{"value": v, "count": n} for v, n in vals]} for f, vals in spec.items()))


def test_shared_facets_keep_common_fields_and_sum_counts():
    out = shared_facets([
        _facets("a", {"brand": [("Aurora", 2), ("Nova", 1)], "storage": [("128", 1)]}),
        _facets("b", {"brand": [("Aurora", 3), ("Volt", 5)], "type": [("pad", 4)]}),
        _facets("c", {}, error="timeout"),   # failed sources do not shrink the set
    ])
    assert out == [{"field_name": "brand", "counts": [
        {"value": "Aurora", "count": 5}, {"value": "Volt", "count": 5}, {"value": "Nova", "count": 1}]}]


def test_shared_facets_drop_fields_a_facetless_source_lacks():
    out = shared_facets([
        _facets("a", {"brand": [("Aurora", 2)]}),
        _facets("b", {}),                    # searched, but exposes no facets
    ])
    assert out == []


def test_shared_facets_ignore_skipped_sources():
    out = shared_facets([
        _facets("a", {"brand": [("Aurora", 2)]}),
        SourceResult(index_id="b", skipped=True),   # never searched
    ])
    assert [f["field_name"] for f in out] == ["brand"]


def test_shared_facets_empty_when_nothing_usable():
    assert shared_facets([]) == []
    assert shared_facets([_facets("a", {}, error="x")]) == []


@pytest.mark.parametrize("user,fixed,expected", [
    ({"brand": ["A"]}, {}, {"brand": ["A"]}),
    ({}, {"in_stock": ["true"]}, {"in_stock": ["true"]}),
    ({"brand": ["A", "B"]}, {"brand": ["B", "C"]}, {"brand": ["B"]}),
    ({"brand": ["A"]}, {"brand": ["C"]}, None),                    # no possible match
    ({"brand": []}, {"type": []}, {}),                              # empty lists mean no filter
    ({"brand": ["A"]}, {"in_stock": ["true"]}, {"brand": ["A"], "in_stock": ["true"]}),
])
def test_combine_filters(user, fixed, expected):
    assert combine(user, fixed) == expected
