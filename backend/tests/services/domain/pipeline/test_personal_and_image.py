# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Pipeline search with shopper history or an image vector: no caching,
history reaches every source, image hits merge by distance."""
import asyncio

from isp.services.domain.pipeline.merge.distance import by_distance
from isp.services.domain.pipeline.models import (
    Pipeline,
    PipelineSettings,
    PipelineSource,
    SourceQuery,
    SourceResult,
)
from isp.services.domain.pipeline.service import PipelineService
from tests.services.domain.pipeline.fakes import FakeCache, FakeRepo, FakeSearcher

PIPE = Pipeline(id="p1", slug="shop", name="Shop", version="v1", settings=PipelineSettings(),
                sources=(PipelineSource("a", "A", 0), PipelineSource("b", "B", 1)))
HISTORY = ({"type": "view", "item_id": "a-1", "category": "phones"},)


class DistanceSearcher(FakeSearcher):
    """Image queries return hits with set distances."""
    DIST = {"a": [0.4, 0.9], "b": [0.1, 0.5]}

    async def search(self, index_id, q):
        self.calls.append((index_id, q))
        hits = tuple({"document": {"id": f"{index_id}-{i}"}, "vector_distance": d}
                     for i, d in enumerate(self.DIST[index_id][:q.per_page]))
        return SourceResult(index_id=index_id, hits=hits, found=len(self.DIST[index_id]))


def test_history_reaches_every_source_and_skips_the_cache():
    cache, searcher = FakeCache(), FakeSearcher({"a": 2, "b": 2})
    svc = PipelineService(FakeRepo(PIPE), searcher, cache)
    asyncio.run(svc.search("shop", SourceQuery(q="", action_history=HISTORY), tab="all"))
    assert {i for i, _ in searcher.calls} == {"a", "b"}
    assert all(q.action_history == HISTORY for _, q in searcher.calls)
    assert cache.store == {}


def test_plain_search_is_still_cached():
    cache = FakeCache()
    svc = PipelineService(FakeRepo(PIPE), FakeSearcher({"a": 2, "b": 2}), cache)
    asyncio.run(svc.search("shop", SourceQuery(q="x"), tab="all"))
    assert len(cache.store) == 1


def test_image_all_tab_merges_by_distance_and_is_not_cached():
    cache, searcher = FakeCache(), DistanceSearcher({"a": 2, "b": 2})
    svc = PipelineService(FakeRepo(PIPE), searcher, cache)
    r = asyncio.run(svc.search("shop", SourceQuery(q="", image_vector=(0.1, 0.2)), tab="all"))
    assert [h["document"]["id"] for h in r.hits] == ["b-0", "a-0", "b-1", "a-1"]
    assert [h["_source"] for h in r.hits] == ["b", "a", "b", "a"]
    assert all(q.image_vector == (0.1, 0.2) for _, q in searcher.calls)
    assert cache.store == {}


def test_by_distance_puts_hits_without_distance_last_and_skips_failed_sources():
    ok = SourceResult("a", hits=({"document": {"id": "x"}}, {"document": {"id": "y"}, "vector_distance": 0.3}))
    bad = SourceResult("b", hits=({"document": {"id": "z"}, "vector_distance": 0.0},), error="boom")
    assert [h["document"]["id"] for h in by_distance([ok, bad], 10)] == ["y", "x"]
    assert by_distance([ok], 1)[0]["document"]["id"] == "y"
