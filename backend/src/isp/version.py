# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""The running ISP version, shown in the API docs and sent in telemetry.

Release images set ``ISP_RELEASE`` to the exact release tag at build time
(.github/workflows/docker-publish.yml).  Source builds fall back to the version in
backend/pyproject.toml, which the publish workflow keeps equal to the release tag.
"""
from __future__ import annotations

import os


def isp_version() -> str:
    release = os.environ.get("ISP_RELEASE", "").strip().lstrip("v")
    if release:
        return release
    from importlib.metadata import PackageNotFoundError, version
    try:
        return version("intelligent-search-platform")
    except PackageNotFoundError:
        return "unknown"
