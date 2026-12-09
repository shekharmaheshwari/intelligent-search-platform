# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Composition root: the one place that picks the adapters for PipelineService."""
from __future__ import annotations

from functools import lru_cache

from isp.services.domain.pipeline.service import PipelineService
from isp.services.infra.database import get_pool
from isp.services.infra.pipeline.index_searcher import IndexSearcher
from isp.services.infra.pipeline.pg_repository import PgPipelineRepository
from isp.services.infra.pipeline.redis_cache import RedisResultCache

CACHE_TTL_S = 30


@lru_cache(maxsize=1)
def get_pipeline_service() -> PipelineService:
    """FastAPI dependency; tests override it with fakes."""
    return PipelineService(
        repo=PgPipelineRepository(get_pool),
        searcher=IndexSearcher(),
        cache=RedisResultCache(),
        cache_ttl_s=CACHE_TTL_S,
    )
