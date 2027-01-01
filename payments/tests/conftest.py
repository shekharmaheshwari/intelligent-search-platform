# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Live tests need two things: explicit selection (`-m live`; the default run excludes them)
and a sandbox key in STRIPE_TEST_SECRET_KEY. Without the key they are skipped, never failed."""
from __future__ import annotations

import os

import pytest


def pytest_collection_modifyitems(config, items):
    key = os.environ.get("STRIPE_TEST_SECRET_KEY", "")
    if key.startswith(("sk_test_", "rk_test_")):
        return
    reason = "needs STRIPE_TEST_SECRET_KEY (a Stripe test-mode key)"
    for item in items:
        if "live" in item.keywords:
            item.add_marker(pytest.mark.skip(reason=reason))
