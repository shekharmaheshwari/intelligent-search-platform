# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""The library stands alone: it imports only the standard library, httpx and itself, and
declares httpx as its only dependency."""
from __future__ import annotations

import ast
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "checkout_adapters"
ALLOWED = set(sys.stdlib_module_names) | {"httpx", "checkout_adapters"}


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(), filename=str(path))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return names


def test_library_imports_only_stdlib_and_httpx():
    found = {f.name: _imports(f) - ALLOWED for f in PACKAGE.rglob("*.py")}
    assert {name: bad for name, bad in found.items() if bad} == {}


def test_library_never_imports_the_application():
    for f in PACKAGE.rglob("*.py"):
        assert "isp" not in _imports(f), f


def test_httpx_is_the_only_dependency():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert [d.split(">")[0].split("=")[0].split("<")[0].strip() for d in project["dependencies"]] == ["httpx"]
