# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Theme package shape and checks (docs/style.md §5).

- ``format`` is checked: newer formats are rejected, older ones migrated;
- ``theme`` may only hold look settings (never a store's logo, photos or copy);
- each layout is validated for its page kind — a ``search`` layout must have
  exactly one ``results``, a ``content`` layout none;
- section content is sample content (placeholder) and is bounded like any page's;
- ``custom_css`` is re-prepared through the trusted pipeline as theme CSS.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from isp.models.custom_css import CustomCss
from isp.models.page import GridConfig, ThemeConfig
from isp.models.page_layout import Section
from isp.services.infra.custom_css import CssError, prepare
from isp.services.infra.site_layout import LayoutError, validate_layout

FORMAT = 1

# Store-specific values a theme must not carry (§5: look and layout only).
STORE_KEYS = {"logo_image", "logo_height", "announcement", "hero_title", "hero_subtitle", "hero_image"}
LOOK_KEYS = set(ThemeConfig.model_fields) - STORE_KEYS


class ThemeError(ValueError):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


class PackageSection(Section):
    id: str = Field("", max_length=64)     # defaults to the role


class PackageLayout(BaseModel):
    aside:    Literal["left", "right", "hidden"] = "left"
    sections: list[PackageSection] = Field(default_factory=list)


class ThemePackage(BaseModel):
    format:      int = FORMAT
    name:        str = Field(..., min_length=1, max_length=80)
    description: str = Field("", max_length=300)
    theme:       dict[str, Any] = Field(default_factory=dict)
    accent_color: str = Field("", pattern=r"^(#[0-9a-fA-F]{3,8})?$")
    # Result columns per width (no page size: that's a page decision).
    grid:        dict[Literal["desktop", "tablet", "mobile"], int] = Field(default_factory=dict)
    layouts:     dict[Literal["search", "content"], PackageLayout] = Field(default_factory=dict)
    custom_css:  CustomCss | None = None


def _migrate(raw: dict) -> dict:
    """Bring older formats up to FORMAT. Format 0 (pre-release) kept accent inside theme."""
    out = dict(raw)
    if out.get("format", 0) == 0:
        theme = dict(out.get("theme") or {})
        if "accent" in theme:
            out.setdefault("accent_color", theme.pop("accent"))
        out["theme"] = theme
        out["format"] = FORMAT
    return out


def validate_package(raw: Any) -> ThemePackage:
    """Checked, normalised package (ids filled, CSS compiled, sections marked placeholder). Raises ThemeError."""
    if not isinstance(raw, dict):
        raise ThemeError(["a theme package is a JSON object"])
    fmt = raw.get("format", 0)
    if not isinstance(fmt, int) or fmt > FORMAT:
        raise ThemeError([f"theme format {fmt!r} is newer than this ISP supports ({FORMAT}) — update ISP to import it"])
    try:
        pkg = ThemePackage.model_validate(_migrate(raw))
    except ValidationError as e:
        raise ThemeError([f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()]) from None

    problems: list[str] = []
    unknown = set(pkg.theme) - set(ThemeConfig.model_fields)
    if unknown:
        problems.append(f"unknown theme settings: {', '.join(sorted(unknown))}")
    store = set(pkg.theme) & STORE_KEYS
    if store:
        problems.append(f"themes carry look only, not store content: remove {', '.join(sorted(store))}")
    try:
        theme = ThemeConfig(**{k: v for k, v in pkg.theme.items() if k in LOOK_KEYS})
    except ValidationError as e:
        problems += [f"theme.{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()]
        theme = None

    try:
        GridConfig(**pkg.grid)
    except ValidationError as e:
        problems += [f"grid.{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()]

    for kind, layout in pkg.layouts.items():
        for s in layout.sections:
            s.id = s.id or s.role
            s.placeholder = bool(s.content)
        try:
            validate_layout([s.model_dump(exclude_none=True) for s in layout.sections], kind=kind, aside=layout.aside)
        except LayoutError as e:
            problems += [f"layouts.{kind}: {p}" for p in e.problems]

    if pkg.custom_css and pkg.custom_css.source.strip():
        try:
            out = prepare(pkg.custom_css.source, lang=pkg.custom_css.lang, owner="theme")
            pkg.custom_css = pkg.custom_css.model_copy(update={"compiled": out.compiled, "hash": out.hash})
        except CssError as e:
            problems += [f"custom_css: {p}" for p in e.problems]
    elif pkg.custom_css:
        pkg.custom_css = None

    if problems:
        raise ThemeError(problems)
    # Keep only the settings the package set, now type-checked.
    pkg.theme = {k: getattr(theme, k) for k in pkg.theme} if theme else {}
    return pkg
