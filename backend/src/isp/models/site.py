# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
A site groups pages under one look and shared sections (docs/style.md §6.1).

Pages keep their own content; the site supplies the theme, site CSS, shared
header/footer/announcement, the page at its root, where the header search
goes, and the default source for ISP-powered sections.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from isp.models.custom_css import CustomCss
from isp.models.page import HEX, ThemeConfig
from isp.models.page_layout import Section
from isp.services.infra.site_layout import LayoutError, validate_layout

SHARED_TYPES = {"announcement", "header", "footer"}
SLUG = r"^[a-z0-9][a-z0-9-]{0,62}$"


class Source(BaseModel):
    index_id:    str = Field("", max_length=12)
    pipeline_id: str = Field("", max_length=12)

    @model_validator(mode="after")
    def _one(self) -> Source:
        if bool(self.index_id) == bool(self.pipeline_id):
            raise ValueError("a source is one index or one pipeline")
        return self


class SiteConfig(BaseModel):
    name:           str = Field(..., min_length=1, max_length=80)
    slug:           str = Field(..., pattern=SLUG)
    accent_color:   str = Field("#6366f1", pattern=HEX)
    theme:          ThemeConfig = Field(default_factory=ThemeConfig)
    custom_css:     CustomCss | None = None      # isp-site layer
    theme_css:      CustomCss | None = None      # applied theme package, isp-theme layer
    shared:         list[Section] = Field(default_factory=list, max_length=10)
    home_page_id:   str = Field("", max_length=64)
    # Where the header search box sends ?q=; "" = the site has no search.
    search_page_id: str = Field("", max_length=64)
    default_source: Source | None = None

    @model_validator(mode="after")
    def _shared(self) -> SiteConfig:
        bad = [s.type for s in self.shared if s.type not in SHARED_TYPES]
        if bad:
            raise ValueError(f"only {', '.join(sorted(SHARED_TYPES))} sections can be shared (got {', '.join(bad)})")
        try:
            validate_layout([s.model_dump(exclude_none=True) for s in self.shared], kind="content")
        except LayoutError as e:
            raise ValueError(f"Invalid shared sections: {e}") from None
        return self


class SiteRecord(BaseModel):
    id:         str
    slug:       str
    config:     SiteConfig
    url:        str = ""
    created_at: str = ""
    updated_at: str = ""


class SitePageSummary(BaseModel):
    id:    str
    slug:  str
    kind:  str
    title: str
