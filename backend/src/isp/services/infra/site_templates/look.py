# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
A template's look: colours, type and layout settings, plus theme CSS and the
template's own CSS or SCSS. A page made from the template starts with it; a
site's theme still wins on pages in that site. Store content (logo, photos,
copy) is never part of it, as with theme packages.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, ValidationError

from isp.models.custom_css import CustomCss
from isp.models.page import ThemeConfig
from isp.services.infra.custom_css import CssError, Owner, prepare
from isp.services.infra.site_themes.package import LOOK_KEYS, STORE_KEYS


class TemplateLook(BaseModel):
    accent_color: str = Field("", pattern=r"^(#[0-9a-fA-F]{3,8})?$")
    theme:        dict[str, Any] = Field(default_factory=dict)
    theme_css:    CustomCss | None = None
    custom_css:   CustomCss | None = None


def _compiled(css: CustomCss | None, owner: Owner, field: str, problems: list[str]) -> CustomCss | None:
    if not css or not css.source.strip():
        return None
    try:
        out = prepare(css.source, lang=css.lang, owner=owner)
    except CssError as e:
        problems += [f"look.{field}: {p}" for p in e.problems]
        return css
    return css.model_copy(update={"compiled": out.compiled, "hash": out.hash})


def check_look(look: TemplateLook) -> list[str]:
    """Problems with ``look``; on success its theme is type-checked and its CSS compiled in place."""
    problems: list[str] = []
    unknown = set(look.theme) - set(ThemeConfig.model_fields)
    if unknown:
        problems.append(f"look.theme: unknown settings: {', '.join(sorted(unknown))}")
    store = set(look.theme) & STORE_KEYS
    if store:
        problems.append(f"look.theme: templates carry look only, not store content: remove {', '.join(sorted(store))}")
    try:
        theme = ThemeConfig(**{k: v for k, v in look.theme.items() if k in LOOK_KEYS})
        look.theme = {k: getattr(theme, k) for k in look.theme if k in LOOK_KEYS}
    except ValidationError as e:
        problems += [f"look.theme.{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()]
    look.theme_css  = _compiled(look.theme_css,  "theme", "theme_css",  problems)
    look.custom_css = _compiled(look.custom_css, "page",  "custom_css", problems)
    return problems
