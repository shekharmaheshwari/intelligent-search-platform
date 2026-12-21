# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
The one trusted path for Site Builder custom CSS (docs/style.md §4.1).

Every save, import and theme application calls :func:`prepare`; clients send
source only and never supply CSS that is served as-is. The preview endpoint
calls the same function, so what the builder shows is what gets published.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Literal

from isp.services.infra.custom_css import policy
from isp.services.infra.custom_css.rewrite import Problem, rewrite

Owner = Literal["theme", "site", "page"]
OWNERS: tuple[Owner, ...] = ("theme", "site", "page")


class CssError(ValueError):
    """CSS that can't be accepted. ``problems`` carries line/column for the editor."""

    def __init__(self, problems: list[Problem | str]):
        self.problems = [p if isinstance(p, Problem) else Problem(0, 0, p) for p in problems]
        super().__init__("; ".join(str(p) for p in self.problems))


@dataclass(frozen=True)
class PreparedCss:
    compiled: str
    hash:     str


def prepare(source: str, lang: str = "css", owner: Owner = "page") -> PreparedCss:
    """Validate, scope and namespace custom CSS (or SCSS). Raises CssError."""
    if owner not in OWNERS:
        raise CssError([f"unknown CSS owner '{owner}'"])
    source = source or ""
    if len(source.encode()) > policy.MAX_SOURCE_BYTES:
        raise CssError([f"custom CSS is larger than {policy.MAX_SOURCE_BYTES // 1000} KB"])
    if not source.strip():
        return PreparedCss("", "")

    if lang == "scss":
        from isp.services.infra.custom_css.scss import compile_scss
        css = compile_scss(source)
    elif lang == "css":
        css = source
    else:
        raise CssError([f"unknown CSS language '{lang}'"])

    compiled, problems, rule_count = rewrite(css, owner)
    if rule_count > policy.MAX_RULES:
        problems.append(Problem(0, 0, f"more than {policy.MAX_RULES} rules"))
    if len(compiled.encode()) > policy.MAX_COMPILED_BYTES:
        problems.append(Problem(0, 0, f"compiled CSS is larger than {policy.MAX_COMPILED_BYTES // 1000} KB"))
    if policy.UNSAFE_OUTPUT.search(compiled):
        problems.append(Problem(0, 0, "contains text that is not allowed in a stylesheet"))
    if problems:
        raise CssError(problems)
    return PreparedCss(compiled, hashlib.sha256(compiled.encode()).hexdigest()[:16])
