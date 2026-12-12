# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

import tomllib
from pathlib import Path

import pytest
from isp.version import isp_version


def test_release_env_wins_and_drops_v_prefix(monkeypatch):
    monkeypatch.setenv("ISP_RELEASE", "v1.3.0")
    assert isp_version() == "1.3.0"


@pytest.mark.parametrize("value", ["", "  "])
def test_falls_back_to_package_version(monkeypatch, value):
    import importlib.metadata
    monkeypatch.setenv("ISP_RELEASE", value)
    monkeypatch.setattr(importlib.metadata, "version", lambda name: "9.9.9")
    assert isp_version() == "9.9.9"


def test_pyproject_version_is_a_release_number():
    """The publish workflow requires release tags to equal this value."""
    version = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text())["project"]["version"]
    assert version != "0.1.0"
    assert all(part.isdigit() for part in version.split("."))
