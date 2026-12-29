# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
PipelineService — searches every source of a pipeline and shapes one answer.

Orchestration only: the parts it combines (fan-out, merge strategies, filters,
facets, card mapping, validation) are separate pure modules, and storage,
search and caching come in through the ports. No database, HTTP or Typesense.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import asdict, replace

from isp.services.domain.pipeline import filters as filter_rules
from isp.services.domain.pipeline.errors import (
    InvalidPipeline,
    PageTooDeep,
    PipelineNotFound,
    UnknownTab,
)
from isp.services.domain.pipeline.facets import shared_facets
from isp.services.domain.pipeline.fanout import fan_out
from isp.services.domain.pipeline.mapping import card_for
from isp.services.domain.pipeline.merge import get_strategy
from isp.services.domain.pipeline.merge.distance import by_distance
from isp.services.domain.pipeline.models import (
    ALL_TAB,
    Pipeline,
    PipelineSearchResult,
    PipelineSource,
    SourceQuery,
    SourceResult,
    Tab,
)
from isp.services.domain.pipeline.ports import (
    PipelineRepository,
    ResultCache,
    SourceSearcher,
)
from isp.services.domain.pipeline.validation import validate

# Non-active tabs only need their result count, so they fetch a single hit.
_COUNT_ONLY = 1
# Most hits one source returns per call (Typesense's per_page cap). The All tab
# fetches page × per_page from each source, so deeper pages are refused.
MAX_SOURCE_FETCH = 250


def all_tab_max_page(p: Pipeline, per_page: int) -> int:
    """Deepest page the merged All tab serves at this page size."""
    return max(1, min(p.settings.max_all_page, MAX_SOURCE_FETCH // per_page))


class PipelineService:
    def __init__(self, repo: PipelineRepository, searcher: SourceSearcher,
                 cache: ResultCache | None = None, cache_ttl_s: int = 30):
        self._repo = repo
        self._searcher = searcher
        self._cache = cache
        self._ttl = cache_ttl_s

    # ── Configuration ────────────────────────────────────────────────────────

    async def get(self, ref: str) -> Pipeline:
        p = await self._repo.get(ref)
        if p is None:
            raise PipelineNotFound(ref)
        return p

    async def list(self) -> list[Pipeline]:
        return await self._repo.list()

    async def create(self, draft: Pipeline) -> Pipeline:
        """Save a new pipeline under a fresh id (any id on ``draft`` is ignored)."""
        return await self.save(replace(draft, id=uuid.uuid4().hex[:12]))

    async def update(self, ref: str, draft: Pipeline) -> Pipeline:
        """Replace an existing pipeline's configuration, keeping its id."""
        current = await self.get(ref)
        return await self.save(replace(draft, id=current.id))

    async def delete(self, ref: str) -> None:
        current = await self.get(ref)
        await self._repo.delete(current.id)

    async def save(self, pipeline: Pipeline) -> Pipeline:
        """Validate, then store. The repository assigns a new ``version``.

        Positions are renumbered 0..n-1 in tab order (ties keep the given
        order), so every later read returns the tabs in the same order.
        """
        errors = validate(pipeline) or await self._check_fixed_filters(pipeline)
        if errors:
            raise InvalidPipeline(errors)
        ordered = sorted(pipeline.sources, key=lambda s: s.position)
        sources = tuple(replace(s, position=i) for i, s in enumerate(ordered))
        return await self._repo.save(replace(pipeline, sources=sources))

    async def _check_fixed_filters(self, p: Pipeline) -> list[str]:
        """A fixed filter on a field the source cannot filter by would never match."""
        errors = []
        for s in p.sources:
            wanted = {f for f, v in s.fixed_filter.items() if v}
            if not wanted:
                continue
            try:
                available = await self._searcher.filterable_fields(s.index_id)
            except LookupError:
                errors.append(f"Unknown source index: {s.index_id}")
                continue
            missing = sorted(wanted - available)
            if missing:
                errors.append(f"{s.label or s.index_id}: cannot filter on {', '.join(missing)}")
        return errors

    # ── Search ───────────────────────────────────────────────────────────────

    async def search(self, ref: str, query: SourceQuery, tab: str | None = None) -> PipelineSearchResult:
        p = await self.get(ref)
        sources = p.enabled_sources()
        active = self._resolve_tab(p, sources, tab)
        if active == ALL_TAB and query.page > all_tab_max_page(p, query.per_page):
            raise PageTooDeep(f"The All tab serves up to page {all_tab_max_page(p, query.per_page)} "
                              "at this page size")

        cache = None if query.personal else self._cache
        key = self._cache_key(p, active, query) if cache else ""
        if cache:
            cached = await cache.get(key)
            if isinstance(cached, PipelineSearchResult):
                return cached

        by_id = {s.index_id: s for s in sources}

        async def call(index_id: str) -> SourceResult:
            # Planning reads the source's schema, so it runs inside fan_out:
            # a failing or slow schema lookup only affects this source.
            q = await self._plan(by_id[index_id], query, active)
            if q is None:   # filters rule this source out: nothing can match
                return SourceResult(index_id=index_id, skipped=True)
            return await self._searcher.search(index_id, q)

        results = await fan_out([s.index_id for s in sources], call,
                                max_concurrency=p.settings.max_concurrency,
                                timeout_s=p.settings.source_timeout_s)
        result = self._shape(p, sources, results, active, query)
        if cache:
            await cache.set(key, result, self._ttl)
        return result

    # ── Steps ────────────────────────────────────────────────────────────────

    @staticmethod
    def _resolve_tab(p: Pipeline, sources: list[PipelineSource], tab: str | None) -> str:
        if tab is None:
            tab = p.settings.default_tab
            # The default source may have been disabled or its index deleted.
            if tab != ALL_TAB and tab not in {s.index_id for s in sources}:
                tab = ALL_TAB if p.settings.show_all_tab or not sources else sources[0].index_id
        if tab == ALL_TAB:
            if not p.settings.show_all_tab:
                raise UnknownTab("This pipeline has no All tab")
            return tab
        if tab not in {s.index_id for s in sources}:
            raise UnknownTab(f"Unknown tab '{tab}'")
        return tab

    async def _plan(self, src: PipelineSource, query: SourceQuery, active: str) -> SourceQuery | None:
        """The query this source runs, or None when it cannot match."""
        combined = filter_rules.combine(query.filters, src.fixed_filter)
        if combined is None:
            return None
        # A source that cannot filter on a field is skipped, not searched unfiltered.
        if combined and set(combined) - await self._searcher.filterable_fields(src.index_id):
            return None
        if active == ALL_TAB:
            # Top page × per_page from each source is enough to merge any page.
            return replace(query, filters=combined, page=1, per_page=query.page * query.per_page)
        if src.index_id == active:
            return replace(query, filters=combined)
        return replace(query, filters=combined, page=1, per_page=_COUNT_ONLY)

    @staticmethod
    def _shape(p: Pipeline, sources: list[PipelineSource], results: list[SourceResult],
               active: str, query: SourceQuery) -> PipelineSearchResult:
        by_id = {r.index_id: r for r in results}
        tabs = [Tab(key=s.index_id, label=s.label, found=by_id[s.index_id].found,
                    error=by_id[s.index_id].error) for s in sources]
        total = sum(r.found for r in results if r.ok)
        if p.settings.show_all_tab:
            tabs.insert(0, Tab(key=ALL_TAB, label="All", found=total))

        if active == ALL_TAB:
            # Image hits share one embedding space, so their distances compare across sources.
            merge = by_distance if query.image_vector is not None else get_strategy(p.settings.merge_strategy)
            merged = merge(results, query.page * query.per_page)
            hits = merged[(query.page - 1) * query.per_page:]
            found, facets = total, shared_facets(results)
            max_page = all_tab_max_page(p, query.per_page)
        else:
            r = by_id[active]
            hits = [{**h, "_source": active} for h in r.hits]
            found, facets, max_page = r.found, list(r.facet_counts), None

        mappings = {s.index_id: s.card_mapping for s in sources}
        hits = [{**h, "_card": card_for(h.get("document", {}), mappings.get(h["_source"], {}))}
                for h in hits]
        return PipelineSearchResult(active_tab=active, tabs=tuple(tabs), hits=tuple(hits),
                                    found=found, page=query.page, facet_counts=tuple(facets),
                                    max_page=max_page)

    @staticmethod
    def _cache_key(p: Pipeline, active: str, query: SourceQuery) -> str:
        raw = json.dumps(asdict(query), sort_keys=True)
        digest = hashlib.sha256(raw.encode()).hexdigest()[:24]
        return f"isp:pipeline:{p.id}:{p.version}:{active}:{digest}"
