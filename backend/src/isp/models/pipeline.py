# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
API schemas for /v1/pipelines and their conversion to and from the domain
models in ``services/domain/pipeline/models.py``.

These only check shapes and types; the rules (unique labels, valid default
tab, limits, …) live in the domain's ``validation`` so every caller gets them.
"""
from __future__ import annotations

from dataclasses import asdict

from pydantic import BaseModel, Field

from isp.models.search import CustomerAction
from isp.services.domain.pipeline import models as dm

# Most recent shopper actions a pipeline search uses for personalisation.
MAX_ACTION_HISTORY = 50


class PipelineSourceIn(BaseModel):
    index_id: str
    label: str
    position: int = 0
    enabled: bool = True
    fixed_filter: dict[str, list[str]] = Field(
        default_factory=dict,
        description="Always applied to this source: field → allowed values.")
    card_mapping: dict[str, str] = Field(
        default_factory=dict,
        description=f"Card role ({', '.join(dm.CARD_ROLES)}) → field path, e.g. images[0].url.")


class PipelineSettingsIn(BaseModel):
    show_all_tab: bool = True
    default_tab: str = dm.ALL_TAB
    merge_strategy: str = "rrf"
    source_timeout_s: float = 1.5
    max_concurrency: int = 8
    max_all_page: int = 10


class PipelineIn(BaseModel):
    """Body for create and update."""
    name: str
    slug: str
    description: str = ""
    sources: list[PipelineSourceIn] = Field(default_factory=list)
    settings: PipelineSettingsIn = Field(default_factory=PipelineSettingsIn)

    def to_domain(self, pipeline_id: str = "") -> dm.Pipeline:
        return dm.Pipeline(
            id=pipeline_id, slug=self.slug.strip(), name=self.name.strip(),
            description=self.description,
            sources=tuple(dm.PipelineSource(**s.model_dump()) for s in self.sources),
            settings=dm.PipelineSettings(**self.settings.model_dump()),
        )


class PipelineOut(PipelineIn):
    id: str
    version: str

    @classmethod
    def from_domain(cls, p: dm.Pipeline) -> PipelineOut:
        return cls(
            id=p.id, version=p.version, name=p.name, slug=p.slug, description=p.description,
            sources=[PipelineSourceIn(**asdict(s)) for s in p.sources],
            settings=PipelineSettingsIn(**asdict(p.settings)),
        )


class PublicTab(BaseModel):
    key: str
    label: str
    # Source tabs: card role → field path, so a storefront can draw cards for
    # this source's own documents (e.g. chat answers). Empty for All.
    card_mapping: dict[str, str] = Field(default_factory=dict)


class PipelinePublic(BaseModel):
    """What a storefront needs to draw the tabs; hides fixed filters and limits."""
    id: str
    slug: str
    name: str
    description: str
    tabs: list[PublicTab]
    default_tab: str

    @classmethod
    def from_domain(cls, p: dm.Pipeline) -> PipelinePublic:
        tabs = [PublicTab(key=s.index_id, label=s.label, card_mapping=dict(s.card_mapping))
                for s in p.enabled_sources()]
        if p.settings.show_all_tab:
            tabs.insert(0, PublicTab(key=dm.ALL_TAB, label="All"))
        keys = {t.key for t in tabs}
        default = p.settings.default_tab if p.settings.default_tab in keys else (tabs[0].key if tabs else "")
        return cls(id=p.id, slug=p.slug, name=p.name, description=p.description,
                   tabs=tabs, default_tab=default)


class PipelineSearchRequest(BaseModel):
    q: str = ""
    tab: str | None = Field(None, description="'all' or a source index id; default from settings.")
    page: int = Field(1, ge=1)
    per_page: int = Field(10, ge=1, le=50)
    mode: str = "hybrid"
    filters: dict[str, list[str]] = Field(default_factory=dict)
    action_history: list[CustomerAction] = Field(
        default_factory=list, max_length=MAX_ACTION_HISTORY,
        description="The shopper's recent actions; each source personalises with its own "
                    "affinity dimensions. Personalised results are not cached.")

    def to_domain(self) -> dm.SourceQuery:
        return dm.SourceQuery(q=self.q, page=self.page, per_page=self.per_page,
                              mode=self.mode, filters=self.filters,
                              action_history=tuple(a.model_dump(exclude_none=True)
                                                   for a in self.action_history))


class TabOut(BaseModel):
    key: str
    label: str
    found: int
    error: str | None = None


class PipelineSearchResponse(BaseModel):
    active_tab: str
    tabs: list[TabOut]
    hits: list[dict] = Field(description="Each hit has `document`, `_source` (index id) and `_card`.")
    found: int
    page: int
    facet_counts: list[dict] = Field(default_factory=list)
    max_page: int | None = Field(None, description="Deepest page this tab serves at this page size; "
                                                     "null when the pipeline sets no limit.")

    @classmethod
    def from_domain(cls, r: dm.PipelineSearchResult) -> PipelineSearchResponse:
        return cls(**asdict(r))
