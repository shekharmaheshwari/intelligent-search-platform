# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Merge strategies and their registry."""
import pytest

from isp.services.domain.pipeline.merge import available, get_strategy, register
from isp.services.domain.pipeline.merge.interleave import interleave
from isp.services.domain.pipeline.merge.registry import UnknownStrategy
from isp.services.domain.pipeline.merge.rrf import rrf
from isp.services.domain.pipeline.models import SourceResult


def _res(index_id, ids, error=None):
    return SourceResult(index_id=index_id, hits=tuple({"document": {"id": i}} for i in ids),
                        found=len(ids), error=error)


def _ids(hits):
    return [(h["_source"], h["document"]["id"]) for h in hits]


def test_rrf_interleaves_by_rank_and_breaks_ties_by_source_order():
    out = rrf([_res("a", ["a1", "a2"]), _res("b", ["b1", "b2", "b3"])], limit=10)
    assert _ids(out) == [("a", "a1"), ("b", "b1"), ("a", "a2"), ("b", "b2"), ("b", "b3")]


def test_rrf_respects_limit_and_skips_failed_sources():
    out = rrf([_res("a", ["a1", "a2"]), _res("x", ["x1"], error="timeout"), _res("b", ["b1"])], limit=2)
    assert _ids(out) == [("a", "a1"), ("b", "b1")]


def test_rrf_keeps_same_doc_id_from_different_sources_apart():
    out = rrf([_res("a", ["1"]), _res("b", ["1"])], limit=10)
    assert _ids(out) == [("a", "1"), ("b", "1")]


def test_rrf_does_not_mutate_input_hits():
    src = _res("a", ["a1"])
    rrf([src], limit=5)
    assert "_source" not in src.hits[0]


def test_rrf_zero_or_negative_limit():
    assert rrf([_res("a", ["a1"])], limit=0) == []
    assert rrf([_res("a", ["a1"])], limit=-1) == []


def test_interleave_round_robin_with_uneven_lists():
    out = interleave([_res("a", ["a1"]), _res("b", ["b1", "b2", "b3"]), _res("c", ["c1", "c2"])], limit=10)
    assert _ids(out) == [("a", "a1"), ("b", "b1"), ("c", "c1"), ("b", "b2"), ("c", "c2"), ("b", "b3")]
    assert len(interleave([_res("a", ["a1", "a2"]), _res("b", ["b1"])], limit=2)) == 2


def test_registry_lookup_register_and_unknown(monkeypatch):
    from isp.services.domain.pipeline.merge import registry
    monkeypatch.setattr(registry, "_STRATEGIES", dict(registry._STRATEGIES))   # no leak to other tests
    assert get_strategy("rrf") is rrf
    assert {"rrf", "interleave"} <= set(available())
    register("first_only", lambda results, limit: list(results[0].hits)[:limit])
    assert "first_only" in available()
    with pytest.raises(UnknownStrategy, match="Available"):
        get_strategy("nope")
