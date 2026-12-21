# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Section rules for Site Builder layouts (services/infra/site_layout)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from isp.models.page import PageConfig
from isp.services.infra.site_layout import LayoutError, RULES, validate_layout


def sec(type_: str, region: str | None, *, id: str | None = None, role: str | None = None,
        variant: str | None = None, content: dict | None = None, settings: dict | None = None,
        children: list | None = None) -> dict:
    s = {
        "id": id or type_, "role": role or id or type_, "type": type_,
        "content": content or {},
        "style": {"variant": variant or RULES["types"][type_]["variants"][0], "settings": settings or {}},
    }
    if region is not None:
        s["region"] = region
    if children is not None:
        s["children"] = children
    return s


def search_page(*extra: dict) -> list[dict]:
    return [
        sec("header", "top"),
        sec("hero", "lead", content={"title": "Shop"}),
        sec("filters", "aside"),
        sec("results", "main"),
        sec("footer", "bottom", content={"text": "©"}),
        *extra,
    ]


def problems(sections, **kw) -> list[str]:
    with pytest.raises(LayoutError) as e:
        validate_layout(sections, **kw)
    return e.value.problems


def test_a_standard_search_page_is_valid():
    validate_layout(search_page())


def test_search_page_needs_exactly_one_results():
    assert any("needs a 'results'" in p for p in problems([sec("header", "top")]))
    two = search_page(sec("results", "main", id="results2", role="results2"))
    assert any("at most 1 'results'" in p for p in problems(two))


def test_content_page_cannot_have_results_or_filters():
    out = problems([sec("hero", "lead"), sec("results", "main")], kind="content")
    assert any("content page can't have a 'results'" in p for p in out)
    validate_layout([sec("hero", "lead"), sec("image-text", "tail")], kind="content")


def test_filters_need_results():
    assert any("'filters' needs a 'results'" in p for p in problems([sec("filters", "aside")], kind="search"))


def test_section_must_be_in_an_allowed_region():
    out = problems(search_page(sec("banner", "aside", id="b1")))
    assert any("can't be in region 'aside'" in p for p in out)


def test_singletons_apply_to_the_composed_page():
    shared = [sec("header", "top", id="site-header", role="site-header")]
    out = problems(search_page(), shared=shared)
    assert any("at most 1 'header'" in p for p in out)
    page_without_header = [s for s in search_page() if s["type"] != "header"]
    validate_layout(page_without_header, shared=shared)


def test_ids_and_roles_are_unique():
    out = problems(search_page(sec("banner", "tail", id="hero", role="promo")))
    assert any("duplicate section id 'hero'" in p for p in out)
    out = problems(search_page(sec("banner", "tail", id="b1", role="hero")))
    assert any("duplicate section role 'hero'" in p for p in out)


def test_unknown_type_variant_and_fields_are_rejected():
    assert any("unknown type" in p for p in problems(search_page(sec("banner", "tail", id="b") | {"type": "marquee"})))
    assert any("unknown variant" in p for p in problems(search_page(sec("banner", "tail", id="b", variant="huge"))))
    out = problems(search_page(sec("banner", "tail", id="b", content={"script": "x"})))
    assert any("'script' is not a content field" in p for p in out)
    out = problems(search_page(sec("banner", "tail", id="b", settings={"text": "x"})))
    assert any("'text' is not a settings field" in p for p in out)


def test_columns_children():
    good = sec("columns", "tail", children=[[sec("banner", None, id="c1")], [sec("image-text", None, id="c2")]])
    validate_layout(search_page(good))

    one = sec("columns", "tail", children=[[sec("banner", None, id="c1")]])
    assert any("2–4 columns" in p for p in problems(search_page(one)))

    nested = sec("columns", "tail", children=[[sec("columns", None, id="inner", children=[[], []])], []])
    out = problems(search_page(nested))
    assert any("'columns' can't be placed inside columns" in p for p in out)

    results_inside = sec("columns", "tail", children=[[sec("results", None, id="r2")], []])
    assert any("'results' can't be placed inside columns" in p for p in problems(search_page(results_inside)))

    not_container = sec("banner", "tail", id="b", children=[[], []])
    assert any("only 'columns' can have children" in p for p in problems(search_page(not_container)))


def test_content_values_are_bounded_and_urls_checked():
    long = sec("banner", "tail", id="b", content={"text": "x" * 3000})
    assert any("longer than" in p for p in problems(search_page(long)))
    bad_url = sec("banner", "tail", id="b", content={"link": "javascript:alert(1)"})
    assert any("not an allowed link" in p for p in problems(search_page(bad_url)))
    nested_bad = sec("feature-cards", "tail", id="f", content={"cards": [{"title": "A", "image": "javascript:x"}]})
    assert any("cards[0].image" in p for p in problems(search_page(nested_bad)))
    ok = sec("image-text", "tail", id="i", content={
        "image": "https://example.com/a.jpg", "buttons": [{"label": "Go", "link": "/s/shop"}],
    })
    validate_layout(search_page(ok))


def test_page_config_accepts_and_rejects_layouts():
    base = {"index_id": "abc"}
    PageConfig(**base)                                   # no layout: derived from blocks
    PageConfig(**base, layout={"aside": "left", "sections": search_page()})
    with pytest.raises(ValidationError, match="Invalid layout"):
        PageConfig(**base, layout={"sections": [sec("header", "top")]})


def test_rules_file_matches_the_site_builder_copy():
    ours = Path(__file__).parents[3] / "src/isp/services/infra/site_layout/rules.json"
    theirs = Path(__file__).parents[4] / "sitebuilder/src/lib/layout/rules.json"
    if not theirs.exists():
        pytest.skip("sitebuilder not checked out next to backend")
    assert json.loads(ours.read_text()) == json.loads(theirs.read_text()), \
        "sitebuilder/src/lib/layout/rules.json must be a copy of the backend's rules.json"


def test_variants_limited_to_regions():
    # a top filter bar or drawer button goes in main; a sidebar in the aside
    page = [s for s in search_page() if s["type"] != "filters"]
    validate_layout(page + [sec("filters", "main", variant="top-bar")], kind="search")
    validate_layout(page + [sec("filters", "main", variant="drawer")], kind="search")
    assert any("goes in main" in p for p in problems(page + [sec("filters", "aside", variant="top-bar")], kind="search"))
    assert any("goes in aside" in p for p in problems(page + [sec("filters", "main", variant="sidebar")], kind="search"))


def test_theme_settings_for_variants():
    from isp.models.page import ThemeConfig, GridConfig
    t = ThemeConfig(font_heading="oswald", font_body="work_sans", badge_position="top-right",
                    card_layout="image-only", in_stock="#2f6b3a", filter_bar_bg="")
    assert t.font_heading == "oswald" and t.card_layout == "image-only"
    assert ThemeConfig().font_heading == ""          # "" = use `font`
    for bad in ({"font_heading": "comic"}, {"in_stock": "green"}, {"badge_position": "middle"}, {"filter_bar_bg": "red"}):
        with pytest.raises(ValidationError):
            ThemeConfig(**bad)
    assert GridConfig(desktop=5).desktop == 5
    with pytest.raises(ValidationError):
        GridConfig(desktop=6)


def test_markdown_has_its_own_length_limit():
    def page(md: str) -> list[dict]:
        return [sec("results", "main"), sec("content", "tail", content={"markdown": md})]

    validate_layout(page("x" * 5000))                       # over the 2000 string limit, fine for markdown
    with pytest.raises(LayoutError) as e:
        validate_layout(page("x" * 20001))
    assert "longer than 20000" in str(e.value.problems if hasattr(e.value, "problems") else e.value)
    with pytest.raises(LayoutError):
        validate_layout([sec("results", "main"), sec("banner", "tail", content={"text": "x" * 2001})])


def _rail(**content):
    return sec("product-rail", "tail", id="rail", content=content)


def test_product_rail_content_checks():
    validate_layout([sec("results", "main"), _rail(source={"index_id": "idx"}, count=24, filters={"type": ["Tree"]})])
    for bad in ({"source": {"index_id": "a", "pipeline_id": "b"}}, {"source": {}}, {"source": "idx"},
                {"count": 25}, {"count": 0}, {"count": True}, {"filters": {"type": "Tree"}}):
        with pytest.raises(LayoutError):
            validate_layout([sec("results", "main"), _rail(**bad)])


def test_at_most_four_rails():
    rails = [sec("product-rail", "tail", id=f"r{i}", content={"source": {"index_id": "i"}}) for i in range(5)]
    with pytest.raises(LayoutError):
        validate_layout([sec("results", "main"), *rails])


def test_content_page_outside_a_site_needs_rail_sources():
    def cfg(**content):
        return {"kind": "content", "layout": {"aside": "hidden", "sections": [_rail(**content)]}}
    PageConfig.model_validate(cfg(source={"index_id": "idx"}))
    PageConfig.model_validate({**cfg(), "site_id": "site-1"})          # the site's default source is checked with the site
    with pytest.raises(ValidationError, match="needs a source"):
        PageConfig.model_validate(cfg())
