# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Template package shape and checks.

A template is the sections a new page starts with, for one page kind, and
optionally a look (colours, type, CSS/SCSS; see look.py). It holds no source
(that is the page's). Its text
is sample text: a page made from it shows a section only once it's edited or
kept, like a built-in template (docs/style.md §2.4).
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from isp.services.infra.site_layout import LayoutError, validate_layout
from isp.services.infra.site_templates.look import TemplateLook, check_look
from isp.services.infra.site_themes.package import PackageLayout, PackageSection

FORMAT = 1


class TemplateError(ValueError):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


class TemplatePackage(BaseModel):
    format:      int = FORMAT
    name:        str = Field(..., min_length=1, max_length=80)
    description: str = Field("", max_length=300)
    kind:        Literal["search", "content"] = "content"
    layout:      PackageLayout = Field(default_factory=lambda: PackageLayout(aside="hidden"))
    look:        TemplateLook | None = None


def _as_sample(sections: list[PackageSection]) -> None:
    for s in sections:
        s.id = s.id or s.role
        s.placeholder = bool(s.content)
        for column in s.children or []:
            _as_sample(column)   # type: ignore[arg-type]


def validate_template(raw: Any) -> TemplatePackage:
    """Checked package, its text marked as sample. Raises TemplateError."""
    if not isinstance(raw, dict):
        raise TemplateError(["a template is a JSON object"])
    fmt = raw.get("format", FORMAT)
    if not isinstance(fmt, int) or fmt > FORMAT:
        raise TemplateError([f"template format {fmt!r} is newer than this ISP supports ({FORMAT})"])
    try:
        pkg = TemplatePackage.model_validate(raw)
    except ValidationError as e:
        raise TemplateError([f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()]) from None
    _as_sample(pkg.layout.sections)
    try:
        validate_layout([s.model_dump(exclude_none=True) for s in pkg.layout.sections], kind=pkg.kind, aside=pkg.layout.aside)
    except LayoutError as e:
        raise TemplateError([f"layout: {p}" for p in e.problems]) from None
    if pkg.look:
        problems = check_look(pkg.look)
        if problems:
            raise TemplateError(problems)
    return pkg
