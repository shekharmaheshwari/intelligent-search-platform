# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
SourceSearcher on ISP indexes: one pipeline source is one index, searched
with the same ``search_service.run_search`` the per-index API uses.

Index metadata and filterable fields are cached in-process for a few seconds,
because a pipeline search looks up every source on every request.
"""
from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

from isp.models import IndexMeta, SearchRequest
from isp.models.search import CustomerAction
from isp.services.domain import index_service, search_service
from isp.services.domain.pipeline.models import SourceQuery, SourceResult
from isp.services.infra import typesense_client as ts
from isp.services.infra.pipeline.image_source import search_images as _search_images

META_TTL_S = 10.0
FIELDS_TTL_S = 60.0


class _TTLCache:
    def __init__(self, ttl_s: float, clock: Callable[[], float] = time.monotonic):
        self._ttl, self._clock, self._items = ttl_s, clock, {}

    def get(self, key):
        hit = self._items.get(key)
        if hit and hit[0] > self._clock():
            return hit[1]
        self._items.pop(key, None)
        return None

    def set(self, key, value) -> None:
        self._items[key] = (self._clock() + self._ttl, value)


def _facet_list(raw) -> tuple[dict, ...]:
    """Facets in Typesense's list shape, which the pipeline domain uses.

    The index search returns ``{field: [{value, count}]}`` when it asks for
    facets, and Typesense's ``[{field_name, counts}]`` otherwise.
    """
    if not raw:
        return ()
    if isinstance(raw, dict):
        return tuple({"field_name": f, "counts": list(c or [])} for f, c in raw.items())
    return tuple(f for f in raw if isinstance(f, dict) and "field_name" in f)


class IndexSearcher:
    """Collaborators are injectable so tests need no database or Typesense."""

    def __init__(
        self,
        get_index: Callable[[str], Awaitable[IndexMeta | None]] = index_service.get_index,
        run_search: Callable[..., Awaitable[dict]] = search_service.run_search,
        facet_fields: Callable[[str], list[str]] = ts.get_facet_fields,
        clock: Callable[[], float] = time.monotonic,
        search_images: Callable[..., Awaitable[SourceResult]] = _search_images,
    ):
        self._get_index = get_index
        self._run_search = run_search
        self._facet_fields = facet_fields
        self._search_images = search_images
        self._meta = _TTLCache(META_TTL_S, clock)
        self._fields = _TTLCache(FIELDS_TTL_S, clock)

    async def _index(self, index_id: str) -> IndexMeta:
        meta = self._meta.get(index_id)
        if meta is None:
            meta = await self._get_index(index_id)
            if meta is None:
                raise LookupError(f"Index '{index_id}' not found")
            self._meta.set(index_id, meta)
        return meta

    async def search(self, index_id: str, query: SourceQuery) -> SourceResult:
        meta = await self._index(index_id)
        if query.image_vector is not None:
            return await self._search_images(meta, index_id, query)
        # model_construct skips SearchRequest's per_page ≤ 50 guard, which is for
        # shopper requests. The pipeline caps its own fetch (MAX_SOURCE_FETCH).
        req = SearchRequest.model_construct(
            q=query.q, page=query.page, per_page=query.per_page, mode=query.mode,
            filters=dict(query.filters), pinned_hits=[],
            action_history=[CustomerAction(**a) for a in query.action_history],
        )
        raw = await self._run_search(meta, req, exclude_vec=True)
        return SourceResult(
            index_id=index_id,
            hits=tuple(raw.get("hits") or ()),
            found=int(raw.get("found") or 0),
            facet_counts=_facet_list(raw.get("facet_counts")),
        )

    async def filterable_fields(self, index_id: str) -> set[str]:
        cached = self._fields.get(index_id)
        if cached is not None:
            return cached
        meta = await self._index(index_id)
        if meta.is_external:
            # run_search scopes external indexes by their own filter and ignores
            # request filters, so they cannot filter on anything.
            fields: set[str] = set()
        else:
            names = await asyncio.to_thread(self._facet_fields, meta.id)
            fields = set(names) - search_service.FACET_EXCLUDE
        self._fields.set(index_id, fields)
        return fields
