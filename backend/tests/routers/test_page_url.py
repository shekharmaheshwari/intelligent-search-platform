# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""A page's live link (PageRecord.url): /p/{slug} when it has a slug, else /p/{id}."""
from __future__ import annotations

from isp.routers.pages import _page_url


def test_page_url_prefers_slug():
    assert _page_url("abc-123", "everyday-store").endswith("/p/everyday-store")


def test_page_url_falls_back_to_id():
    assert _page_url("abc-123", "").endswith("/p/abc-123")
