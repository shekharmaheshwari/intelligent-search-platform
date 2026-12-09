# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Interfaces the pipeline domain depends on. Infrastructure adapters implement
them (Postgres repository, index searcher, Redis cache); tests use fakes.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from isp.services.domain.pipeline.models import Pipeline, SourceQuery, SourceResult


class PipelineRepository(Protocol):
    async def get(self, ref: str) -> Pipeline | None:
        """Load by id or slug."""
    async def list(self) -> list[Pipeline]: ...
    async def save(self, pipeline: Pipeline) -> Pipeline: ...
    async def delete(self, pipeline_id: str) -> bool: ...


class SourceSearcher(Protocol):
    async def search(self, index_id: str, query: SourceQuery) -> SourceResult:
        """Search one source. May raise; the fan-out turns errors into results."""

    async def filterable_fields(self, index_id: str) -> set[str]:
        """Fields this source can filter on. A source that lacks a field the
        shopper filters by is skipped rather than searched unfiltered.
        Raises ``LookupError`` when the source does not exist."""


class ResultCache(Protocol):
    async def get(self, key: str) -> object | None: ...
    async def set(self, key: str, value: object, ttl_s: int) -> None: ...


class MergeStrategy(Protocol):
    def __call__(self, results: Sequence[SourceResult], limit: int) -> list[dict]:
        """Merge ranked hits from several sources into one ranked list of at
        most ``limit`` hits. Each hit keeps its ``_source`` index id."""
