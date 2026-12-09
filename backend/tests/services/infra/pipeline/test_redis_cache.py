# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""RedisResultCache: JSON round trip, and Redis trouble is never an error."""
import asyncio

from isp.services.domain.pipeline.models import PipelineSearchResult, Tab
from isp.services.infra.pipeline.redis_cache import RedisResultCache

RESULT = PipelineSearchResult(
    active_tab="all",
    tabs=(Tab("all", "All", 3), Tab("phones", "Phones", 3), Tab("acc", "Accessories", 0, error="timeout")),
    hits=({"document": {"id": "p1", "price": 9.5}, "_source": "phones", "_card": {"title": "P1"}},),
    found=3, page=1,
    facet_counts=({"field_name": "brand", "counts": [{"value": "A", "count": 3}]},),
    max_page=10,
)


class FakeRedis:
    def __init__(self):
        self.store, self.ttls = {}, {}

    async def get(self, key):
        return self.store.get(key)

    async def set(self, key, value, ex=None):
        self.store[key] = value.encode()
        self.ttls[key] = ex


class BrokenRedis:
    async def get(self, key):
        raise ConnectionError("down")

    async def set(self, key, value, ex=None):
        raise ConnectionError("down")


def test_round_trip_keeps_the_result_equal():
    r = FakeRedis()
    cache = RedisResultCache(lambda: r)
    asyncio.run(cache.set("k", RESULT, 30))
    assert r.ttls["k"] == 30
    assert asyncio.run(cache.get("k")) == RESULT
    assert asyncio.run(cache.get("missing")) is None


def test_redis_errors_and_missing_client_are_swallowed():
    cache = RedisResultCache(BrokenRedis)
    asyncio.run(cache.set("k", RESULT, 30))
    assert asyncio.run(cache.get("k")) is None

    def no_client():
        raise RuntimeError("no redis")
    cache = RedisResultCache(no_client)
    asyncio.run(cache.set("k", RESULT, 30))
    assert asyncio.run(cache.get("k")) is None


def test_only_search_results_are_stored():
    r = FakeRedis()
    asyncio.run(RedisResultCache(lambda: r).set("k", {"not": "a result"}, 30))
    assert r.store == {}
