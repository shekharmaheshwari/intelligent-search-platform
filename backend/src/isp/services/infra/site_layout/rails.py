# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Content checks for ISP-powered product rails (docs/style.md §6.2).

Mirrors sitebuilder/src/lib/layout/rails.ts.
"""
from __future__ import annotations

RAIL_TYPE = "product-rail"
COUNT_MAX = 24


def rail_problems(content: dict, where: str) -> list[str]:
    """Problems with a rail's source, count and filters (shape only; existence is not checked)."""
    out: list[str] = []
    src = content.get("source")
    if src is not None:
        ok = isinstance(src, dict) and set(src) <= {"index_id", "pipeline_id"} and \
            sum(bool(isinstance(src.get(k), str) and src.get(k)) for k in ("index_id", "pipeline_id")) == 1
        if not ok:
            out.append(f"{where}: source needs exactly one of index_id or pipeline_id")
    count = content.get("count")
    if count is not None and (not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= COUNT_MAX):
        out.append(f"{where}: count must be 1–{COUNT_MAX}")
    filters = content.get("filters")
    if filters is not None and not (
        isinstance(filters, dict)
        and all(isinstance(v, list) and all(isinstance(x, str) for x in v) for v in filters.values())
    ):
        out.append(f"{where}: filters must map a field to a list of values")
    return out


def rails_without_source(sections: list[dict]) -> list[str]:
    """Ids of rails (also inside columns) with no source of their own."""
    out: list[str] = []
    for s in sections:
        if s.get("type") == RAIL_TYPE and not (s.get("content") or {}).get("source"):
            out.append(str(s.get("id")))
        for col in s.get("children") or []:
            out += rails_without_source(col)
    return out

