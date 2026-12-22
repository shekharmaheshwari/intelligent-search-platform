# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Banner blocks on a page: content checks and limits."""
import pytest
from pydantic import ValidationError

from isp.models.page import MAX_BANNERS, PageConfig

BASE = [{"id": "nav", "type": "nav"}, {"id": "search", "type": "search"}, {"id": "grid", "type": "grid"}, {"id": "footer", "type": "footer"}]


def page(*banners: dict) -> PageConfig:
    blocks = BASE[:2] + [{"id": f"banner-{i}", "type": "banner", "banner": b} for i, b in enumerate(banners)] + BASE[2:]
    return PageConfig(index_id="i1", blocks=blocks)


def test_banner_between_blocks_keeps_its_content():
    cfg = page({"title": "Club 727", "text": "Join by the 10th", "image": "https://x.test/a.jpg",
                "layout": "image-left", "style": "accent", "button_label": "Join", "button_url": "/club"})
    banner = cfg.blocks[2]
    assert banner.type == "banner" and banner.banner.layout == "image-left"
    assert banner.banner.button_url == "/club"


@pytest.mark.parametrize("bad", [
    {"button_url": "javascript:alert(1)"},
    {"image": "javascript:alert(1)"},
    {"image": "data:text/html;base64,PGI+"},
    {"layout": "sideways"},
    {"title": "x" * 121},
])
def test_unsafe_or_invalid_banner_is_refused(bad):
    with pytest.raises(ValidationError):
        page(bad)


def test_banner_limit_and_unique_ids():
    page(*[{"title": str(i)} for i in range(MAX_BANNERS)])
    with pytest.raises(ValidationError, match="at most"):
        page(*[{"title": str(i)} for i in range(MAX_BANNERS + 1)])
    with pytest.raises(ValidationError, match="own id"):
        PageConfig(index_id="i1", blocks=BASE + [{"id": "nav", "type": "banner"}])
