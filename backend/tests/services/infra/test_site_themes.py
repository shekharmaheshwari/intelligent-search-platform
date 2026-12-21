# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Theme packages (docs/style.md §5): format, look-only settings, layouts per kind, CSS, presets."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from isp.services.infra.site_themes import FORMAT, ThemeError, validate_package

PRESETS = Path(__file__).resolve().parents[4] / "sitebuilder" / "src" / "themes"


def sec(role, type_, region, variant, **content):
    s = {"role": role, "type": type_, "region": region, "style": {"variant": variant, "settings": {}}}
    if content:
        s["content"] = content
    return s


def search_layout(*extra):
    return {"aside": "left", "sections": [sec("filters", "filters", "aside", "sidebar"),
                                          sec("results", "results", "main", "grid"), *extra]}


def pkg(**over):
    p = {"format": FORMAT, "name": "T", "theme": {"background": "#ffffff"}, "layouts": {"search": search_layout()}}
    p.update(over)
    return p


def problems(raw) -> str:
    with pytest.raises(ThemeError) as e:
        validate_package(raw)
    return "; ".join(e.value.problems)


@pytest.mark.skipif(not PRESETS.exists(), reason="sitebuilder presets not present")
@pytest.mark.parametrize("name", ["default", "minimal", "bold", "garden", "midnight"])
def test_builtin_presets_validate(name):
    p = validate_package(json.loads((PRESETS / f"{name}.json").read_text()))
    assert p.name
    if p.custom_css:
        assert p.custom_css.compiled.startswith(".isp-page")


def test_ids_default_to_roles_and_content_is_placeholder():
    p = validate_package(pkg(layouts={"search": search_layout(sec("hero", "hero", "lead", "centered", title="Sample"))}))
    hero = next(s for s in p.layouts["search"].sections if s.role == "hero")
    assert hero.id == "hero" and hero.placeholder is True
    assert next(s for s in p.layouts["search"].sections if s.role == "results").placeholder is False


def test_format_checks_and_migration():
    assert "newer" in problems(pkg(format=FORMAT + 1))
    old = pkg(format=0, theme={"accent": "#123456", "background": "#ffffff"})
    p = validate_package(old)
    assert p.format == FORMAT and p.accent_color == "#123456" and "accent" not in p.theme


def test_theme_is_look_only_and_typed():
    assert "store content" in problems(pkg(theme={"logo_image": "https://x.example/l.png"}))
    assert "store content" in problems(pkg(theme={"hero_title": "Our shop"}))
    assert "unknown theme settings" in problems(pkg(theme={"sparkle": True}))
    assert "theme." in problems(pkg(theme={"font_heading": "comic"}))
    assert validate_package(pkg(theme={"font_heading": "oswald"})).theme == {"font_heading": "oswald"}


def test_layouts_are_checked_per_kind():
    no_results = {"aside": "left", "sections": [sec("header", "header", "top", "logo-left")]}
    assert "results" in problems(pkg(layouts={"search": no_results}))
    assert "layouts.content" in problems(pkg(layouts={"content": search_layout()}))
    assert "goes in main" in problems(pkg(layouts={"search": {"aside": "left", "sections": [
        sec("filters", "filters", "aside", "top-bar"), sec("results", "results", "main", "grid")]}}))
    assert "not an allowed link" in problems(pkg(layouts={"search": search_layout(
        sec("header", "header", "top", "logo-left", links=[{"label": "x", "url": "javascript:alert(1)"}]))}))


def test_grid_bounds():
    assert validate_package(pkg(grid={"desktop": 5})).grid == {"desktop": 5}
    assert "grid" in problems(pkg(grid={"desktop": 9}))


def test_css_is_prepared_as_theme_css():
    p = validate_package(pkg(custom_css={"source": "@keyframes a { to { opacity: 1 } } .x { animation: a 1s }",
                                         "compiled": "body{display:none}"}))
    assert "isp-theme-a" in p.custom_css.compiled and "display:none" not in p.custom_css.compiled
    assert "custom_css" in problems(pkg(custom_css={"source": ".x { background: url(https://x.example/a.png) }"}))
    assert validate_package(pkg(custom_css={"source": "  "})).custom_css is None


def test_not_an_object():
    assert "JSON object" in problems([1, 2])
