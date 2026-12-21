# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Bounded SCSS compile with the Dart Sass standalone binary (docs/style.md §4.4).

- source size is checked before compile (``prepare``); output ≤ 500 KB here;
- ``@use`` / ``@forward`` / ``@import`` of anything but ``sass:`` built-ins is
  rejected before compile, and the compiler gets no load paths, so it can't
  read files;
- runs in an empty temp directory with a minimal environment, a wall-clock
  timeout, CPU and (on Linux) memory limits, and at most a few at a time.

The compiled CSS then goes through the normal CSS checks.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading

from isp.services.infra.custom_css import policy

SASS_BIN        = os.environ.get("ISP_SASS_BIN", "")
TIMEOUT_SECONDS = float(os.environ.get("ISP_SASS_TIMEOUT", "2"))
CPU_SECONDS     = int(os.environ.get("ISP_SASS_CPU_SECONDS", "2"))
# The Dart VM reserves a large address space up front; this limits real data use.
MEMORY_MB       = int(os.environ.get("ISP_SASS_MEMORY_MB", "256"))
MAX_OUTPUT      = 500_000
CONCURRENCY     = int(os.environ.get("ISP_SASS_CONCURRENCY", "2"))

_slots = threading.BoundedSemaphore(CONCURRENCY)
_IMPORT = re.compile(r"@(use|forward|import)\s+(?P<q>['\"])(?P<url>[^'\"]*)(?P=q)", re.IGNORECASE)
_BARE_IMPORT = re.compile(r"@(use|forward|import)\b(?!\s*['\"])", re.IGNORECASE)
_LOCATION = re.compile(r"(\d+):(\d+)")


def _error(message: str, line: int = 0, column: int = 0):
    from isp.services.infra.custom_css import CssError
    from isp.services.infra.custom_css.rewrite import Problem
    return CssError([Problem(line, column, message)])


def binary() -> str | None:
    """Path to the sass binary, or None when SCSS isn't available on this server."""
    return SASS_BIN or shutil.which("sass")


def _check_imports(source: str) -> None:
    for m in _IMPORT.finditer(source):
        if not m.group("url").startswith("sass:"):
            line = source.count("\n", 0, m.start()) + 1
            raise _error(f"@{m.group(1)} may only load sass: built-in modules (e.g. @use 'sass:math')", line, 1)
    m = _BARE_IMPORT.search(source)
    if m:
        raise _error(f"@{m.group(1)} needs a quoted sass: module", source.count("\n", 0, m.start()) + 1, 1)


def _limits() -> None:      # pragma: no cover - runs in the child process
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    if sys.platform.startswith("linux") and MEMORY_MB > 0:
        limit = MEMORY_MB * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_DATA, (limit, limit))


def compile_scss(source: str) -> str:
    _check_imports(source)
    exe = binary()
    if not exe:
        raise _error("SCSS isn't available on this server — use plain CSS")
    if not _slots.acquire(timeout=5):
        raise _error("The SCSS compiler is busy — try again in a moment")
    try:
        with tempfile.TemporaryDirectory(prefix="isp-sass-") as cwd:
            try:
                proc = subprocess.run(
                    [exe, "--stdin", "--no-source-map", "--style=expanded", "--no-charset", "--quiet"],
                    input=source.encode(), capture_output=True, cwd=cwd,
                    env={"PATH": "/usr/bin:/bin", "HOME": cwd},
                    timeout=TIMEOUT_SECONDS, preexec_fn=_limits if os.name == "posix" else None,
                )
            except subprocess.TimeoutExpired:
                raise _error(f"SCSS took longer than {TIMEOUT_SECONDS:g}s to compile") from None
    finally:
        _slots.release()

    if proc.returncode != 0:
        text = proc.stderr.decode(errors="replace").strip()
        first = text.splitlines()[0] if text else "SCSS failed to compile"
        loc = _LOCATION.search(text)
        line, col = (int(loc.group(1)), int(loc.group(2))) if loc else (0, 0)
        if proc.returncode < 0:
            first = "SCSS used too much time or memory"
        raise _error(first.removeprefix("Error: "), line, col)
    if len(proc.stdout) > MAX_OUTPUT:
        raise _error(f"compiled SCSS is larger than {MAX_OUTPUT // 1000} KB")
    css = proc.stdout.decode()
    if len(css.encode()) > policy.MAX_COMPILED_BYTES * 5:
        raise _error("compiled SCSS is too large")
    return css
