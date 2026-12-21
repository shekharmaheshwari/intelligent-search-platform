# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Custom CSS attached to a theme, site or page (docs/style.md §4).

Clients send ``lang`` and ``source``. ``compiled`` and ``hash`` are written only
by :func:`compiled_css` on the backend; anything a client sends there is
replaced on save, so the served stylesheet always came through the pipeline.
"""
from __future__ import annotations

from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field

from isp.services.infra.custom_css import CssError, Owner, policy, prepare


class CustomCss(BaseModel):
    lang:     Literal["css", "scss"] = "css"
    source:   str = Field("", max_length=policy.MAX_SOURCE_BYTES)
    compiled: str = ""
    hash:     str = ""


def problems_detail(e: CssError) -> dict:
    return {
        "message":  "Custom CSS has problems",
        "problems": [{"line": p.line, "column": p.column, "message": p.message} for p in e.problems],
    }


def compiled_css(css: CustomCss | None, owner: Owner) -> CustomCss | None:
    """Recompile ``css`` from its source; 422 with line/column problems if it's rejected."""
    if css is None:
        return None
    try:
        out = prepare(css.source, lang=css.lang, owner=owner)
    except CssError as e:
        raise HTTPException(422, problems_detail(e)) from None
    return css.model_copy(update={"compiled": out.compiled, "hash": out.hash})
