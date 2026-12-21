# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Validate a composed page layout against ``rules.json``.

"Composed" means site-shared sections plus the page's own (docs/style.md §2.2):
pass both lists and the per-page limits apply to the combination.
Raises :class:`LayoutError` with every problem found, not just the first.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

from .rails import RAIL_TYPE, rail_problems

RULES: dict[str, Any] = json.loads((Path(__file__).parent / "rules.json").read_text())

_ID = re.compile(r"^[A-Za-z0-9_-]{1,%d}$" % RULES["limits"]["id"])
# Same policy as section content images today: http(s) URL, uploaded image data URL,
# a site-relative path, or empty.
_URL = re.compile(
    r"^(|https?://\S+|/[^\s]*|#[^\s]*|mailto:\S+|tel:[+\d\s()-]+|"
    r"data:image/(png|jpeg|webp|gif|svg\+xml);base64,[A-Za-z0-9+/=]+)$",
)
_DATA_URL_MAX = 350_000


class LayoutError(ValueError):
    """A layout that breaks the section rules. ``problems`` lists each one."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


def _walk(sections: Iterable[dict], depth: int = 0) -> Iterable[tuple[dict, int]]:
    for s in sections:
        yield s, depth
        for column in s.get("children") or []:
            yield from _walk(column, depth + 1)


def _check_value(value: Any, path: str, problems: list[str], depth: int = 0) -> None:
    """Size and URL limits on free-form content/style values."""
    lim = RULES["limits"]
    if depth > lim["depth"]:
        problems.append(f"{path}: nested too deeply")
        return
    if isinstance(value, str):
        key = re.sub(r"\[\d+\]$", "", path.rsplit(".", 1)[-1])
        if key in RULES["url_keys"]:
            if not _URL.match(value.strip()):
                problems.append(f"{path}: not an allowed link or image URL")
            elif value.startswith("data:") and len(value) > _DATA_URL_MAX:
                problems.append(f"{path}: image is too large")
        else:
            cap = lim["markdown"] if key == "markdown" else lim["string"]
            if len(value) > cap:
                problems.append(f"{path}: longer than {cap} characters")
    elif isinstance(value, list):
        if len(value) > lim["list"]:
            problems.append(f"{path}: more than {lim['list']} items")
        for i, v in enumerate(value):
            _check_value(v, f"{path}[{i}]", problems, depth + 1)
    elif isinstance(value, dict):
        for k, v in value.items():
            if not isinstance(k, str) or len(k) > lim["id"]:
                problems.append(f"{path}: invalid key")
                continue
            # Nested objects (buttons, cards, links) use their own keys; URL checks apply by key name.
            _check_value(v, f"{path}.{k}", problems, depth + 1)
    elif value is not None and not isinstance(value, (bool, int, float)):
        problems.append(f"{path}: unsupported value")


def _check_section(s: dict, kind: str, in_columns: bool, problems: list[str]) -> None:
    sid = s.get("id", "?")
    where = f"section '{sid}'"
    spec = RULES["types"].get(s.get("type"))
    if spec is None:
        problems.append(f"{where}: unknown type '{s.get('type')}'")
        return
    t = s["type"]
    if not _ID.match(str(s.get("id", ""))):
        problems.append(f"{where}: id must be 1–{RULES['limits']['id']} letters, digits, '-' or '_'")
    if not _ID.match(str(s.get("role", ""))):
        problems.append(f"{where}: role must be 1–{RULES['limits']['id']} letters, digits, '-' or '_'")
    if kind not in spec["kinds"]:
        problems.append(f"{where}: a {kind} page can't have a '{t}' section")
    if in_columns:
        if t in RULES["not_in_columns"]:
            problems.append(f"{where}: '{t}' can't be placed inside columns")
    elif s.get("region") not in spec["regions"]:
        problems.append(f"{where}: '{t}' can't be in region '{s.get('region')}' (allowed: {', '.join(spec['regions'])})")

    style = s.get("style") or {}
    if style.get("variant") not in spec["variants"]:
        problems.append(f"{where}: unknown variant '{style.get('variant')}' for '{t}'")
    else:
        placed = spec.get("variant_regions", {}).get(style.get("variant"))
        if placed and not in_columns and s.get("region") not in placed:
            problems.append(f"{where}: the '{style.get('variant')}' {t} goes in {' or '.join(placed)}")
    for part, allowed in (("content", spec["content"]), ("settings", spec["style"])):
        data = (s.get("content") if part == "content" else style.get("settings")) or {}
        if not isinstance(data, dict):
            problems.append(f"{where}: {part} must be an object")
            continue
        for key, value in data.items():
            if key not in allowed:
                problems.append(f"{where}: '{key}' is not a {part} field of '{t}'")
            else:
                _check_value(value, f"{where}.{part}.{key}", problems)

    if t == RAIL_TYPE and isinstance(s.get("content"), dict):
        problems.extend(rail_problems(s["content"], where))

    children = s.get("children")
    if children is not None:
        lim = RULES["limits"]
        if not spec.get("container"):
            problems.append(f"{where}: only 'columns' can have children")
        elif not isinstance(children, list) or not lim["columns_min"] <= len(children) <= lim["columns_max"]:
            problems.append(f"{where}: columns need {lim['columns_min']}–{lim['columns_max']} columns")
    elif spec.get("container"):
        problems.append(f"{where}: columns need children")


def validate_layout(
    sections: list[dict],
    kind: str = "search",
    shared: list[dict] | None = None,
    aside: str = "left",
) -> None:
    """Check a composed page (``shared`` site sections + ``sections``). Raises LayoutError."""
    problems: list[str] = []
    if kind not in RULES["page_kinds"]:
        raise LayoutError([f"unknown page kind '{kind}'"])
    if aside not in RULES["aside_positions"]:
        problems.append(f"unknown aside position '{aside}'")

    composed = list(shared or []) + list(sections)
    flat = list(_walk(composed))
    if len(flat) > RULES["limits"]["sections"]:
        problems.append(f"more than {RULES['limits']['sections']} sections")

    ids: set[str] = set()
    roles: set[str] = set()
    counts: dict[str, int] = {}
    for s, depth in flat:
        if not isinstance(s, dict):
            problems.append("every section must be an object")
            continue
        if depth > 1:
            problems.append(f"section '{s.get('id', '?')}': columns can't be nested")
        _check_section(s, kind, depth > 0, problems)
        sid, role = s.get("id"), s.get("role")
        if sid in ids:
            problems.append(f"duplicate section id '{sid}'")
        if role in roles:
            problems.append(f"duplicate section role '{role}'")
        ids.add(sid)
        roles.add(role)
        counts[s.get("type")] = counts.get(s.get("type"), 0) + 1

    for t, spec in RULES["types"].items():
        n = counts.get(t, 0)
        if spec.get("max") is not None and n > spec["max"]:
            problems.append(f"at most {spec['max']} '{t}' section{'s' if spec['max'] > 1 else ''} per page (found {n})")
        if kind == "search" and spec.get("min_search") and n < spec["min_search"]:
            problems.append(f"a search page needs a '{t}' section")
        if n and spec.get("requires") and not counts.get(spec["requires"]):
            problems.append(f"'{t}' needs a '{spec['requires']}' section on the page")

    if problems:
        raise LayoutError(problems)
