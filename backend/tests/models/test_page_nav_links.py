# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Header links on a page: kept in order, unsafe links refused, count capped."""
import pytest
from pydantic import ValidationError

from isp.models.nav_links import MAX_NAV_LINKS
from isp.models.page import PageConfig


def test_links_kept_in_order():
    cfg = PageConfig(index_id="i1", nav_links=[
        {"label": "Home", "url": "https://groundedgardens.us/"},
        {"label": "Shop", "url": "/collections/all"},
        {"label": "Contact", "url": "mailto:hi@example.com"},
        {"label": "Events"},
    ])
    assert [l.label for l in cfg.nav_links] == ["Home", "Shop", "Contact", "Events"]
    assert cfg.nav_links[3].url == ""


def test_old_pages_have_no_links():
    assert PageConfig(index_id="i1").nav_links == []


@pytest.mark.parametrize("bad", [
    {"label": "x", "url": "javascript:alert(1)"},
    {"label": "", "url": "/"},
    {"label": "x" * 41, "url": "/"},
])
def test_bad_link_rejected(bad):
    with pytest.raises(ValidationError):
        PageConfig(index_id="i1", nav_links=[bad])


def test_too_many_links_rejected():
    with pytest.raises(ValidationError):
        PageConfig(index_id="i1", nav_links=[{"label": f"L{i}", "url": "/"} for i in range(MAX_NAV_LINKS + 1)])
