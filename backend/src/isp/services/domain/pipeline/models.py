# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Pipeline domain models — plain, immutable dataclasses.

A *pipeline* groups existing sources (indexes) behind one search API. These
types carry no persistence or HTTP concerns; adapters convert them to and from
database rows and API schemas.
"""
from __future__ import annotations

from dataclasses import dataclass, field

ALL_TAB = "all"

# Card roles a source can map to its own field names (dot paths, ``images[0]``).
CARD_ROLES = ("title", "price", "image", "badge", "url", "subtitle")


@dataclass(frozen=True)
class PipelineSource:
    """One source inside a pipeline, with its per-pipeline settings."""
    index_id: str
    label: str
    position: int = 0
    enabled: bool = True
    # Always applied to this source: field → allowed values (AND across fields).
    fixed_filter: dict[str, list[str]] = field(default_factory=dict)
    # Card role → field path in this source's documents.
    card_mapping: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class PipelineSettings:
    """Behaviour and limits. Defaults keep fan-out cost bounded."""
    show_all_tab: bool = True
    default_tab: str = ALL_TAB
    merge_strategy: str = "rrf"
    source_timeout_s: float = 1.5
    max_concurrency: int = 8
    # Deepest page the merged "All" tab serves; each source fetches
    # page × per_page hits, so this caps the cost of deep paging.
    max_all_page: int = 10


@dataclass(frozen=True)
class Pipeline:
    id: str
    slug: str
    name: str
    sources: tuple[PipelineSource, ...] = ()
    description: str = ""
    settings: PipelineSettings = field(default_factory=PipelineSettings)
    # Changes whenever the pipeline is edited; part of cache keys.
    version: str = ""

    def enabled_sources(self) -> list[PipelineSource]:
        """Enabled sources in tab order."""
        return sorted((s for s in self.sources if s.enabled), key=lambda s: s.position)

    def source(self, index_id: str) -> PipelineSource | None:
        return next((s for s in self.sources if s.index_id == index_id), None)


@dataclass(frozen=True)
class SourceQuery:
    """What one source is asked for. Mirrors the per-index search request."""
    q: str
    page: int = 1
    per_page: int = 10
    mode: str = "hybrid"
    filters: dict[str, list[str]] = field(default_factory=dict)
    # The shopper's recent actions (CustomerAction dicts), for personalised ranking.
    action_history: tuple[dict, ...] = ()
    # Set for image search: the query's image embedding. Sources search their
    # product images with it instead of running the text search.
    image_vector: tuple[float, ...] | None = None

    @property
    def personal(self) -> bool:
        """Results depend on this shopper or this photo, so they are not cached."""
        return bool(self.action_history) or self.image_vector is not None


@dataclass(frozen=True)
class SourceResult:
    """One source's answer. ``error`` is set instead of raising, so one
    failing source never fails the whole pipeline response."""
    index_id: str
    hits: tuple[dict, ...] = ()
    found: int = 0
    facet_counts: tuple[dict, ...] = ()
    error: str | None = None
    elapsed_ms: float = 0.0
    skipped: bool = False   # filters ruled the source out, so it was never searched

    @property
    def ok(self) -> bool:
        return self.error is None


@dataclass(frozen=True)
class Tab:
    key: str          # ALL_TAB or a source index_id
    label: str
    found: int
    error: str | None = None


@dataclass(frozen=True)
class PipelineSearchResult:
    active_tab: str
    tabs: tuple[Tab, ...]
    hits: tuple[dict, ...]
    found: int
    page: int
    facet_counts: tuple[dict, ...] = ()
    # Deepest page this tab serves at this page size; None = no pipeline limit.
    max_page: int | None = None
