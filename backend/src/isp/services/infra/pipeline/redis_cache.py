# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
ResultCache on Redis for pipeline search results, stored as JSON.

Redis being down is never an error: results just aren't cached.
"""
from __future__ import annotations

import json
import logging
from collections.abc import Callable
from dataclasses import asdict

from isp.config import settings
from isp.services.domain.pipeline.models import PipelineSearchResult, Tab

log = logging.getLogger(__name__)


def result_to_json(r: PipelineSearchResult) -> str:
    return json.dumps(asdict(r))


def result_from_json(raw: str | bytes) -> PipelineSearchResult:
    d = json.loads(raw)
    return PipelineSearchResult(
        active_tab=d["active_tab"],
        tabs=tuple(Tab(**t) for t in d["tabs"]),
        hits=tuple(d["hits"]),
        found=d["found"],
        page=d["page"],
        facet_counts=tuple(d.get("facet_counts") or ()),
        max_page=d.get("max_page"),
    )


def _default_client():
    import redis.asyncio as aioredis
    return aioredis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)


class RedisResultCache:
    def __init__(self, client_factory: Callable[[], object] = _default_client):
        self._factory = client_factory
        self._client = None

    def _redis(self):
        if self._client is None:
            try:
                self._client = self._factory()
            except Exception:
                log.debug("pipeline cache: no Redis client", exc_info=True)
        return self._client

    async def get(self, key: str) -> PipelineSearchResult | None:
        r = self._redis()
        if r is None:
            return None
        try:
            raw = await r.get(key)
            return result_from_json(raw) if raw else None
        except Exception:
            log.debug("pipeline cache get failed", exc_info=True)
            return None

    async def set(self, key: str, value: object, ttl_s: int) -> None:
        r = self._redis()
        if r is None or not isinstance(value, PipelineSearchResult):
            return
        try:
            await r.set(key, result_to_json(value), ex=ttl_s)
        except Exception:
            log.debug("pipeline cache set failed", exc_info=True)
