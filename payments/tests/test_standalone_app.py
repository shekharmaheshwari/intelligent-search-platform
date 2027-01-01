# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""The example application runs on the library alone: it opens a checkout, verifies a signed
webhook and reads a ProviderEvent without importing ISP or touching a database."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "examples" / "standalone_app" / "app.py"


def _run(*args: str) -> dict:
    out = subprocess.run([sys.executable, str(APP), *args], capture_output=True, text=True, timeout=120, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_standalone_app_works_offline_without_isp():
    result = _run()
    assert result == {"mode": "offline", "key_problems": [], "session": "cs_test_example", "event_kind": "paid",
                      "paid_total": 3000, "order_id": "EX-1", "closed": "expired", "isp_loaded": False}


@pytest.mark.live
def test_standalone_app_against_stripe_test_mode():
    result = _run("--live")
    assert result["mode"] == "live" and result["session"].startswith("cs_test_")
    assert result["event_kind"] == "paid" and result["closed"] == "expired" and result["isp_loaded"] is False
