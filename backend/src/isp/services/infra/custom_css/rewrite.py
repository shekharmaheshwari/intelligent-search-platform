# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Check, scope and namespace one stylesheet (docs/style.md §4.2, §4.5).

- every top-level selector is prefixed with the page root (``.isp-page``);
  ``:root`` / ``html`` / ``body`` map to it;
- ``@keyframes``, ``@font-face`` families and container names defined here are
  renamed ``isp-<owner>-<name>`` (and their uses rewritten), so theme, site and
  page CSS can't collide or reach outside the page;
- at-rules, properties, functions and URLs are checked against ``policy``.

Output is re-serialised from the parsed tokens, never copied from the input.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

import tinycss2
from tinycss2 import ast

from isp.services.infra.custom_css import policy

SCOPE = ".isp-page"
_ROOT = re.compile(r"^(?::root|html|body)(?![\w-])", re.IGNORECASE)
_LAYER_NAME = re.compile(r"^[A-Za-z_][\w-]*(\.[A-Za-z_][\w-]*)*$")


@dataclass
class Problem:
    line:    int
    column:  int
    message: str

    def __str__(self) -> str:
        return f"line {self.line}, column {self.column}: {self.message}"


@dataclass
class _Ctx:
    owner:      str
    keyframes:  set[str] = field(default_factory=set)
    families:   set[str] = field(default_factory=set)
    containers: set[str] = field(default_factory=set)
    problems:   list[Problem] = field(default_factory=list)
    rules:      int = 0

    def fail(self, node, message: str) -> None:
        self.problems.append(Problem(getattr(node, "source_line", 0), getattr(node, "source_column", 0), message))

    def ns(self, name: str) -> str:
        return f"isp-{self.owner}-{name}"


def _blocks(content) -> list:
    return tinycss2.parse_blocks_contents(content or [], skip_comments=True, skip_whitespace=True)


def _ser(tokens: Iterable) -> str:
    return tinycss2.serialize(list(tokens)).strip()


# ── collect names defined in this stylesheet ─────────────────────────────────
def _collect(nodes: list, ctx: _Ctx) -> None:
    for node in nodes:
        if isinstance(node, ast.AtRule):
            kw = node.lower_at_keyword
            if kw in ("keyframes", "-webkit-keyframes"):
                name = [t for t in node.prelude if t.type in ("ident", "string")]
                if name:
                    ctx.keyframes.add(name[0].value)
            elif kw == "font-face":
                for d in _blocks(node.content):
                    if isinstance(d, ast.Declaration) and d.lower_name == "font-family":
                        fam = [t for t in d.value if t.type in ("ident", "string")]
                        if fam:
                            ctx.families.add(" ".join(t.value for t in fam) if all(t.type == "ident" for t in fam) else fam[0].value)
            elif node.content is not None:
                _collect(_blocks(node.content), ctx)
        elif isinstance(node, ast.QualifiedRule):
            for d in _blocks(node.content):
                if isinstance(d, ast.Declaration) and d.lower_name in ("container-name", "container"):
                    names = _ser(d.value).split("/")[0].split()
                    ctx.containers.update(n for n in names if n.lower() != "none")
                elif isinstance(d, ast.QualifiedRule):
                    _collect([d], ctx)


# ── selectors ────────────────────────────────────────────────────────────────
def _split_top_level(text: str) -> list[str]:
    parts, depth, quote, cur = [], 0, "", []
    for ch in text:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
            continue
        cur.append(ch)
    parts.append("".join(cur).strip())
    return [p for p in parts if p]


def _scope_selector(sel: str) -> str:
    """Prefix with the page root; leading :root/html/body become the root itself."""
    rest, rooted, spaced = sel, False, False
    while True:
        m = _ROOT.match(rest)
        if not m:
            break
        rooted = True
        after = rest[m.end():]
        spaced = after[:1].isspace()
        rest = after.lstrip()
    if not rooted:
        return f"{SCOPE} {sel}"
    if not rest:
        return SCOPE
    # "body.dark .x" → root with that class; "html body .x" → descendant of the root.
    return f"{SCOPE}{'' if not spaced and rest[0] in '.[:#' else ' '}{rest}"


def _scope_prelude(node, ctx: _Ctx) -> str | None:
    text = _ser(node.prelude)
    if not text:
        ctx.fail(node, "empty selector")
        return None
    selectors = _split_top_level(text)
    if any(s.startswith("&") or " &" in f" {s}" for s in selectors):
        ctx.fail(node, "'&' is only allowed inside a nested rule")
        return None
    return ", ".join(_scope_selector(s) for s in selectors)


# ── declaration values ───────────────────────────────────────────────────────
def _check_value(tokens: list, ctx: _Ctx, decl) -> list:
    """Check URLs and functions; returns the (possibly rewritten) tokens."""
    out = []
    for t in tokens:
        if t.type == "error":
            ctx.fail(decl, f"invalid value ({t.message})")
        elif t.type == "url":
            if not policy.url_allowed(t.value, font=False):
                ctx.fail(decl, f"url() may only point to an uploaded ISP asset or a small data: image (got '{t.value[:60]}')")
        elif t.type == "function":
            name = t.lower_name
            if name in policy.REJECTED_FUNCTIONS:
                ctx.fail(decl, f"{name}() is not allowed")
            if name in policy.URL_FUNCTIONS:
                for arg in t.arguments:
                    if arg.type == "string" and not policy.url_allowed(arg.value):
                        ctx.fail(decl, f"{name}() may only point to an uploaded ISP asset or a small data: image")
                    if arg.type == "url" and not policy.url_allowed(arg.value):
                        ctx.fail(decl, f"{name}() may only point to an uploaded ISP asset or a small data: image")
            t.arguments = _check_value(list(t.arguments), ctx, decl)
        elif t.type in ("() block", "[] block", "{} block"):
            t.content = _check_value(list(t.content), ctx, decl)
        elif t.type in ("string", "ident") and "javascript:" in t.value.lower().replace(" ", ""):
            ctx.fail(decl, "'javascript:' is not allowed")
        out.append(t)
    return out


_FAMILY = re.compile(r"^[\w -]{1,64}$")


def _string(value: str) -> ast.StringToken:
    return ast.StringToken(0, 0, value, '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"')


def _rename(tokens: list, names: set[str], ctx: _Ctx) -> list:
    """Rename idents/strings that are names defined in this stylesheet."""
    out = []
    for t in tokens:
        if t.type == "ident" and t.value in names:
            t = ast.IdentToken(t.source_line, t.source_column, ctx.ns(t.value))
        elif t.type == "string" and t.value in names:
            t = _string(ctx.ns(t.value))
        elif t.type == "function":
            t.arguments = _rename(list(t.arguments), names, ctx)
        out.append(t)
    return out


def _declaration(d: ast.Declaration, ctx: _Ctx, *, font_face: bool = False) -> str | None:
    name = d.lower_name
    if name in policy.REJECTED_PROPERTIES:
        ctx.fail(d, f"'{d.name}' is not allowed (it is global to the document)")
        return None
    value = list(d.value)
    if font_face and name == "src":
        for t in value:
            if t.type == "error":
                ctx.fail(d, f"invalid value ({t.message})")
                continue
            url = t.value if t.type == "url" else (t.arguments[0].value if t.type == "function" and t.lower_name == "url" and t.arguments and t.arguments[0].type == "string" else None)
            if url is not None and not policy.url_allowed(url, font=True):
                ctx.fail(d, "@font-face src may only point to an uploaded ISP font")
            if t.type == "function" and t.lower_name not in ("url", "format", "tech", "local"):
                ctx.fail(d, f"{t.name}() is not allowed in @font-face src")
            if t.type == "function" and t.lower_name == "local":
                ctx.fail(d, "local() fonts are not allowed")
    else:
        value = _check_value(value, ctx, d)
    if name in ("animation", "animation-name"):
        value = _rename(value, ctx.keyframes, ctx)
    elif font_face and name == "font-family":
        fam = [t for t in value if t.type in ("ident", "string")]
        joined = " ".join(t.value for t in fam) if all(t.type == "ident" for t in fam) else (fam[0].value if fam else "")
        if not _FAMILY.match(joined):
            ctx.fail(d, "font family names may use letters, digits, spaces, '-' and '_'")
            return None
        return f"font-family: {tinycss2.serialize([_string(ctx.ns(joined))])}"
    elif name in ("font-family", "font"):
        value = _rename(value, ctx.families, ctx)
    elif name in ("container-name", "container"):
        value = _rename(value, ctx.containers, ctx)
    important = " !important" if d.important else ""
    return f"{d.name}: {_ser(value)}{important}"


# ── rules ────────────────────────────────────────────────────────────────────
def _body(content, ctx: _Ctx, depth: int, *, font_face: bool = False, nested_ok: bool = True) -> str:
    parts = []
    for item in _blocks(content):
        if isinstance(item, ast.Declaration):
            decl = _declaration(item, ctx, font_face=font_face)
            if decl:
                parts.append(decl + ";")
        elif isinstance(item, ast.QualifiedRule) and nested_ok:
            ctx.rules += 1
            if depth + 1 > policy.MAX_NESTING:
                ctx.fail(item, f"rules nested more than {policy.MAX_NESTING} deep")
                continue
            parts.append(f"{_ser(item.prelude)} {{ {_body(item.content, ctx, depth + 1)} }}")
        elif isinstance(item, ast.AtRule):
            # Conditional at-rules may also nest inside a style rule.
            rendered = _at_rule(item, ctx, depth + 1, nested=True)
            if rendered:
                parts.append(rendered)
        elif isinstance(item, ast.ParseError):
            ctx.fail(item, item.message)
        elif isinstance(item, ast.QualifiedRule):
            ctx.fail(item, "nested rules aren't allowed here")
    return " ".join(parts)


def _at_rule(node: ast.AtRule, ctx: _Ctx, depth: int, *, nested: bool = False) -> str | None:
    kw = node.lower_at_keyword
    base = kw.removeprefix("-webkit-")
    if base not in policy.ALLOWED_AT_RULES:
        ctx.fail(node, f"@{node.at_keyword} is not allowed")
        return None
    if depth > policy.MAX_NESTING:
        ctx.fail(node, f"rules nested more than {policy.MAX_NESTING} deep")
        return None
    prelude = _ser(node.prelude)

    if base == "keyframes":
        if nested:
            ctx.fail(node, "@keyframes must be at the top level")
            return None
        names = [t for t in node.prelude if t.type in ("ident", "string")]
        if len(names) != 1:
            ctx.fail(node, "@keyframes needs one name")
            return None
        steps = []
        for step in _blocks(node.content):
            if isinstance(step, ast.QualifiedRule):
                ctx.rules += 1
                steps.append(f"{_ser(step.prelude)} {{ {_body(step.content, ctx, depth + 1, nested_ok=False)} }}")
            elif isinstance(step, ast.ParseError):
                ctx.fail(step, step.message)
        return f"@{kw} {ctx.ns(names[0].value)} {{ {' '.join(steps)} }}"

    if base == "font-face":
        if nested:
            ctx.fail(node, "@font-face must be at the top level")
            return None
        return f"@font-face {{ {_body(node.content, ctx, depth, font_face=True, nested_ok=False)} }}"

    if base == "layer":
        names = [n.strip() for n in prelude.split(",") if n.strip()]
        if node.content is None:
            if not names or not all(_LAYER_NAME.match(n) for n in names):
                ctx.fail(node, "invalid @layer statement")
                return None
            return f"@layer {', '.join(names)};"
        if len(names) > 1 or (names and not _LAYER_NAME.match(names[0])):
            ctx.fail(node, "invalid @layer name")
            return None
        inner = _rules(_blocks(node.content), ctx, depth + 1) if not nested else _body(node.content, ctx, depth + 1)
        return f"@layer {names[0] if names else ''} {{ {inner} }}".replace("@layer  {", "@layer {")

    # media / supports / container
    if node.content is None:
        ctx.fail(node, f"@{kw} needs a block")
        return None
    if base == "container":
        prelude = _ser(_rename(list(node.prelude), ctx.containers, ctx))
    if re.search(r"<\s*/|<!|<\s*$", prelude):
        ctx.fail(node, "invalid condition")
        return None
    inner = _body(node.content, ctx, depth + 1) if nested else _rules(_blocks(node.content), ctx, depth + 1)
    return f"@{kw} {prelude} {{ {inner} }}"


def _rules(nodes: list, ctx: _Ctx, depth: int = 0) -> str:
    out = []
    for node in nodes:
        if isinstance(node, ast.QualifiedRule):
            ctx.rules += 1
            selector = _scope_prelude(node, ctx)
            if selector:
                out.append(f"{selector} {{ {_body(node.content, ctx, depth + 1)} }}")
        elif isinstance(node, ast.AtRule):
            rendered = _at_rule(node, ctx, depth)
            if rendered:
                out.append(rendered)
        elif isinstance(node, ast.ParseError):
            ctx.fail(node, node.message)
    return "\n".join(out)


def rewrite(css: str, owner: str) -> tuple[str, list[Problem], int]:
    """Scoped, namespaced CSS plus every problem found and the rule count."""
    ctx = _Ctx(owner=owner)
    nodes = tinycss2.parse_stylesheet(css, skip_comments=True, skip_whitespace=True)
    _collect(nodes, ctx)
    out = _rules(nodes, ctx)
    return out, ctx.problems, ctx.rules
