# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Sites (docs/style.md §6.1): shared sections, composed checks, search destination, sources, content pages."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from isp.models.page import PageConfig
from isp.models.site import SiteConfig
from isp.services.infra.sites import SiteError, check_page_in_site, check_site


def sec(id_, type_, region, variant=None, settings=None, **content):
    from isp.services.infra.site_layout import RULES
    return {"id": id_, "role": id_, "type": type_, "region": region, "content": content,
            "style": {"variant": variant or RULES["types"][type_]["variants"][0], "settings": settings or {}}}


HEADER = sec("header", "header", "top", settings={"search": "box"})
FOOTER = sec("footer", "footer", "bottom", text="©")


def site(**over) -> SiteConfig:
    base = {"name": "Garden", "slug": "garden", "shared": [HEADER, FOOTER], "search_page_id": "search"}
    base.update(over)
    return SiteConfig.model_validate(base)


def search_page(*extra, **over) -> PageConfig:
    sections = [sec("results", "results", "main"), *extra]
    return PageConfig.model_validate({"index_id": "idx", "slug": "search", "site_id": "s1",
                                      "layout": {"aside": "left", "sections": sections}, **over})


def content_page(*sections, **over) -> PageConfig:
    return PageConfig.model_validate({"kind": "content", "slug": "home", "site_id": "s1",
                                      "layout": {"aside": "hidden", "sections": list(sections)}, **over})


def problems(fn, *a) -> str:
    with pytest.raises(SiteError) as e:
        fn(*a)
    return "; ".join(e.value.problems)


def test_content_pages_have_no_source_and_need_a_layout():
    content_page(sec("hero", "hero", "lead", title="Hi"))
    with pytest.raises(ValidationError, match="no index"):
        content_page(index_id="idx")
    with pytest.raises(ValidationError, match="needs a layout"):
        PageConfig(kind="content")
    with pytest.raises(ValidationError):    # content pages can't have results
        content_page(sec("results", "results", "main"))


def test_only_header_footer_announcement_can_be_shared():
    with pytest.raises(ValidationError, match="can be shared"):
        site(shared=[sec("hero", "hero", "lead")])
    with pytest.raises(ValidationError, match="slug"):
        site(slug="Not A Slug")


def test_composed_page_cannot_duplicate_shared_sections():
    assert "at most 1 'header'" in problems(check_page_in_site, site(), "p", content_page(sec("header", "header", "top")))
    # hiding the shared one doesn't free the slot
    page = content_page(sec("header", "header", "top"), hidden_shared=["header"])
    assert "at most 1 'header'" in problems(check_page_in_site, site(), "p", page)
    check_page_in_site(site(), "p", content_page(sec("hero", "hero", "lead", title="Hi")))


def test_header_search_needs_a_search_page():
    page = content_page(sec("hero", "hero", "lead", title="Hi"))
    assert "no search page" in problems(check_page_in_site, site(search_page_id=""), "p", page)
    no_search = sec("header", "header", "top", settings={"search": "none"})
    check_page_in_site(site(search_page_id="", shared=[no_search]), "p", page)
    # a page hiding the shared header doesn't need one
    check_page_in_site(site(search_page_id=""), "p", content_page(sec("hero", "hero", "lead"), hidden_shared=["header"]))


def test_site_names_the_broken_page():
    pages = {"search": search_page(), "home": content_page(sec("header", "header", "top"))}
    msg = problems(check_site, site(home_page_id="home"), pages)
    assert "page 'home'" in msg and "header" in msg
    assert "home page must be" in problems(check_site, site(home_page_id="nope"), {"search": search_page()})
    assert "search page must be a page" in problems(check_site, site(search_page_id="nope"), {})


def test_search_page_must_be_a_search_page():
    assert "must be a search page" in problems(check_page_in_site, site(), "search", content_page(sec("hero", "hero", "lead")))


def test_pages_in_a_site_need_explicit_layouts():
    legacy = PageConfig(index_id="idx", site_id="s1")
    assert "customise the layout" in problems(check_page_in_site, site(), "p", legacy)


def test_isp_powered_sections_need_a_source():
    rail = sec("rail", "product-rail", "tail", title="New")
    assert "needs a source" in problems(check_page_in_site, site(), "p", content_page(rail))
    check_page_in_site(site(default_source={"index_id": "idx"}), "p", content_page(rail))
    with pytest.raises(ValidationError):
        site(default_source={"index_id": "a", "pipeline_id": "b"})
