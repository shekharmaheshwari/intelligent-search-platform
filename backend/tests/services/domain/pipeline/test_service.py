# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""PipelineService with in-memory fakes for the repository, searcher and cache."""
import asyncio
from dataclasses import replace

import pytest

from isp.services.domain.pipeline.errors import (
    InvalidPipeline,
    PageTooDeep,
    PipelineNotFound,
    UnknownTab,
)
from isp.services.domain.pipeline.models import (
    Pipeline,
    PipelineSearchResult,
    PipelineSettings,
    PipelineSource,
    SourceQuery,
    SourceResult,
)
from isp.services.domain.pipeline.service import PipelineService


class FakeRepo:
    def __init__(self, *pipelines):
        self.items = {p.id: p for p in pipelines}

    async def get(self, ref):
        return self.items.get(ref) or next((p for p in self.items.values() if p.slug == ref), None)

    async def list(self):
        return list(self.items.values())

    async def save(self, p):
        self.items[p.id] = p
        return p

    async def delete(self, pid):
        return self.items.pop(pid, None) is not None


class FakeSearcher:
    """Each source has N docs ``<id>-0 .. <id>-N``; records every query."""
    def __init__(self, sizes, fields=None, fail=()):
        self.sizes, self.fail, self.calls = sizes, set(fail), []
        self.fields = fields or {i: {"brand", "price"} for i in sizes}

    async def search(self, index_id, q: SourceQuery):
        self.calls.append((index_id, q))
        if index_id in self.fail:
            raise RuntimeError("boom")
        n = self.sizes[index_id]
        start = (q.page - 1) * q.per_page
        ids = [f"{index_id}-{i}" for i in range(n)][start:start + q.per_page]
        return SourceResult(
            index_id=index_id, found=n,
            hits=tuple({"document": {"id": d, "name": d.upper(), "title": d}} for d in ids),
            facet_counts=({"field_name": "brand", "counts": [{"value": index_id, "count": n}]},))

    async def filterable_fields(self, index_id):
        return self.fields[index_id]


class SchemaFailingSearcher(FakeSearcher):
    """``filterable_fields`` raises for some sources and hangs for others."""
    def __init__(self, *a, broken=(), hanging=(), **kw):
        super().__init__(*a, **kw)
        self.broken, self.hanging = set(broken), set(hanging)

    async def filterable_fields(self, index_id):
        if index_id in self.broken:
            raise ConnectionError("schema lookup failed")
        if index_id in self.hanging:
            await asyncio.sleep(10)
        return await super().filterable_fields(index_id)


class FakeCache:
    def __init__(self):
        self.store = {}

    async def get(self, key):
        return self.store.get(key)

    async def set(self, key, value, ttl_s):
        self.store[key] = value


def _pipeline(**settings):
    return Pipeline(id="p1", slug="mobile-store", name="Mobile Store", version="v1",
                    settings=PipelineSettings(**settings), sources=(
                        PipelineSource("phones", "Phones", 0, card_mapping={"title": "name"}),
                        PipelineSource("acc", "Accessories", 1),
                        PipelineSource("watch", "Watches", 2)))


def _svc(pipeline=None, searcher=None, cache=None):
    searcher = searcher or FakeSearcher({"phones": 2, "acc": 5, "watch": 1})
    return PipelineService(FakeRepo(pipeline or _pipeline()), searcher, cache), searcher


def _run(coro):
    return asyncio.run(coro)


def _ids(result):
    return [(h["_source"], h["document"]["id"]) for h in result.hits]


# ── All tab ──────────────────────────────────────────────────────────────────

def test_all_tab_merges_every_source_with_counts_facets_and_cards():
    svc, s = _svc()
    r = _run(svc.search("mobile-store", SourceQuery(q="charger", per_page=4)))
    assert r.active_tab == "all"
    assert [(t.key, t.found) for t in r.tabs] == [("all", 8), ("phones", 2), ("acc", 5), ("watch", 1)]
    assert _ids(r) == [("phones", "phones-0"), ("acc", "acc-0"), ("watch", "watch-0"), ("phones", "phones-1")]
    assert r.found == 8
    assert r.facet_counts[0]["field_name"] == "brand"
    assert r.hits[0]["_card"]["title"] == "PHONES-0"      # mapped: title ← name
    assert r.hits[1]["_card"]["title"] == "acc-0"         # unmapped: same-named field
    # each source fetched page 1 with page × per_page hits
    assert {(i, q.page, q.per_page) for i, q in s.calls} == {("phones", 1, 4), ("acc", 1, 4), ("watch", 1, 4)}


def test_all_tab_second_page_slices_the_merged_list():
    svc, s = _svc()
    r = _run(svc.search("p1", SourceQuery(q="x", page=2, per_page=3)))
    assert _ids(r) == [("phones", "phones-1"), ("acc", "acc-1"), ("acc", "acc-2")]
    assert {q.per_page for _, q in s.calls} == {6}


def test_all_tab_page_is_capped():
    svc, _ = _svc(_pipeline(max_all_page=2))
    with pytest.raises(PageTooDeep):
        _run(svc.search("p1", SourceQuery(q="x", page=3)))


# ── Source tabs ──────────────────────────────────────────────────────────────

def test_source_tab_pages_the_active_source_and_counts_the_others():
    svc, s = _svc()
    r = _run(svc.search("p1", SourceQuery(q="x", page=2, per_page=2), tab="acc"))
    assert r.active_tab == "acc"
    assert _ids(r) == [("acc", "acc-2"), ("acc", "acc-3")]
    assert r.found == 5
    assert {i: (q.page, q.per_page) for i, q in s.calls} == {
        "acc": (2, 2), "phones": (1, 1), "watch": (1, 1)}
    assert [(t.key, t.found) for t in r.tabs][1:] == [("phones", 2), ("acc", 5), ("watch", 1)]


def test_default_tab_from_settings_and_hidden_all_tab():
    svc, _ = _svc(_pipeline(show_all_tab=False, default_tab="watch"))
    r = _run(svc.search("p1", SourceQuery(q="x")))
    assert r.active_tab == "watch"
    assert [t.key for t in r.tabs] == ["phones", "acc", "watch"]
    with pytest.raises(UnknownTab):
        _run(svc.search("p1", SourceQuery(q="x"), tab="all"))


def test_unknown_or_disabled_tab_is_rejected():
    p = _pipeline()
    p = replace(p, sources=(p.sources[0], replace(p.sources[1], enabled=False), p.sources[2]))
    svc, s = _svc(p)
    with pytest.raises(UnknownTab):
        _run(svc.search("p1", SourceQuery(q="x"), tab="acc"))
    with pytest.raises(UnknownTab):
        _run(svc.search("p1", SourceQuery(q="x"), tab="nope"))
    _run(svc.search("p1", SourceQuery(q="x")))
    assert "acc" not in {i for i, _ in s.calls}            # disabled source never searched


# ── Filters ──────────────────────────────────────────────────────────────────

def test_fixed_filter_is_added_to_that_source_only():
    p = _pipeline()
    p = replace(p, sources=(p.sources[0], replace(p.sources[1], fixed_filter={"in_stock": ["true"]}), p.sources[2]))
    svc, s = _svc(p)
    _run(svc.search("p1", SourceQuery(q="x", filters={"brand": ["A"]})))
    got = {i: q.filters for i, q in s.calls}
    assert got["acc"] == {"brand": ["A"], "in_stock": ["true"]}
    assert got["phones"] == {"brand": ["A"]}


def test_source_without_the_filtered_field_is_skipped_not_searched_unfiltered():
    searcher = FakeSearcher({"phones": 2, "acc": 5, "watch": 1},
                            fields={"phones": {"brand"}, "acc": {"brand", "type"}, "watch": set()})
    svc, s = _svc(searcher=searcher)
    r = _run(svc.search("p1", SourceQuery(q="x", filters={"brand": ["A"]})))
    assert {i for i, _ in s.calls} == {"phones", "acc"}
    assert {t.key: t.found for t in r.tabs}["watch"] == 0


def test_impossible_filter_combination_skips_the_source():
    p = _pipeline()
    p = replace(p, sources=(replace(p.sources[0], fixed_filter={"brand": ["Aurora"]}),) + p.sources[1:])
    svc, s = _svc(p)
    _run(svc.search("p1", SourceQuery(q="x", filters={"brand": ["Nova"]})))
    assert "phones" not in {i for i, _ in s.calls}


# ── Failures, cache, configuration ───────────────────────────────────────────

def test_one_failing_source_marks_its_tab_and_others_still_answer():
    svc, _ = _svc(searcher=FakeSearcher({"phones": 2, "acc": 5, "watch": 1}, fail={"acc"}))
    r = _run(svc.search("p1", SourceQuery(q="x", per_page=10)))
    tabs = {t.key: t for t in r.tabs}
    assert tabs["acc"].error == "RuntimeError"
    assert tabs["all"].found == 3
    assert {src for src, _ in _ids(r)} == {"phones", "watch"}


def test_failing_or_hanging_schema_lookup_only_affects_that_source():
    searcher = SchemaFailingSearcher({"phones": 2, "acc": 5, "watch": 1},
                                     broken={"acc"}, hanging={"watch"})
    svc, _ = _svc(_pipeline(source_timeout_s=0.2), searcher=searcher)
    r = _run(svc.search("p1", SourceQuery(q="x", filters={"brand": ["A"]})))
    tabs = {t.key: t for t in r.tabs}
    assert tabs["acc"].error == "ConnectionError"
    assert tabs["watch"].error == "timeout"
    assert tabs["phones"].error is None and tabs["phones"].found == 2
    assert {src for src, _ in _ids(r)} == {"phones"}


def test_unknown_pipeline():
    svc, _ = _svc()
    with pytest.raises(PipelineNotFound):
        _run(svc.search("missing", SourceQuery(q="x")))


def test_cache_hit_skips_searching_and_key_changes_with_version():
    cache = FakeCache()
    svc, s = _svc(cache=cache)
    first = _run(svc.search("p1", SourceQuery(q="x")))
    calls = len(s.calls)
    assert _run(svc.search("p1", SourceQuery(q="x"))) is first
    assert len(s.calls) == calls
    _run(svc.search("p1", SourceQuery(q="y")))                 # different query: miss
    assert len(s.calls) > calls
    assert all(isinstance(v, PipelineSearchResult) for v in cache.store.values())
    keys = set(cache.store)
    svc._repo.items["p1"] = replace(_pipeline(), version="v2")  # edited pipeline: new keys
    _run(svc.search("p1", SourceQuery(q="x")))
    assert set(cache.store) - keys


def test_save_validates_before_storing():
    svc, _ = _svc()
    with pytest.raises(InvalidPipeline) as e:
        _run(svc.save(replace(_pipeline(), slug="Bad Slug")))
    assert any("Slug" in err for err in e.value.errors)
    saved = _run(svc.save(replace(_pipeline(), name="Renamed")))
    assert _run(svc.get("p1")).name == saved.name == "Renamed"
