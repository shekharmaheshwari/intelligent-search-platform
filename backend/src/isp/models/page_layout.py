# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Page layout: sections placed in regions (docs/style.md §2).

Shapes only; the rules (allowed regions, per-page limits, content and style
fields) are checked by ``isp.services.infra.site_layout.validate_layout``.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

Region = Literal["top", "lead", "aside", "main", "tail", "bottom"]


class SectionStyle(BaseModel):
    """Theme-owned presentation of a section."""
    variant:  str = Field(..., max_length=64)
    settings: dict[str, Any] = Field(default_factory=dict)


class Section(BaseModel):
    id:      str = Field(..., max_length=64)
    # Stable slot name themes match on (unique per page), e.g. "hero", "promo-1".
    role:    str = Field(..., max_length=64)
    type:    str = Field(..., max_length=64)
    region:  Region | None = None              # None only inside a columns container
    visible: bool = True
    # Page-owned: text, images, links, items, queries. Never replaced by a theme.
    content: dict[str, Any] = Field(default_factory=dict)
    style:   SectionStyle
    # Sample content from a theme package; not shown on the published page until edited (§2.4).
    placeholder: bool = False
    # `columns` only: one stack of sections per column.
    children: list[list[Section]] | None = None


class PageLayout(BaseModel):
    aside:    Literal["left", "right", "hidden"] = "left"
    sections: list[Section] = Field(default_factory=list)

    def section_dicts(self) -> list[dict[str, Any]]:
        return [s.model_dump(exclude_none=True) for s in self.sections]


Section.model_rebuild()
