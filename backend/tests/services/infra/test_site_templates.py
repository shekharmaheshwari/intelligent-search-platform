# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""validate_template: sample text, ids, page-kind rules and format."""
import os

import pytest

from isp.services.infra.site_templates import TemplateError, validate_template

HERO = {"role": "hero", "type": "hero", "region": "lead", "content": {"title": "Hi"}, "style": {"variant": "centered", "settings": {}}}


def test_ids_and_sample_text():
    pkg = validate_template({"name": "T", "layout": {"aside": "hidden", "sections": [HERO, {"role": "gap", "type": "spacer", "region": "main", "style": {"variant": "default", "settings": {}}}]}})
    assert [s.id for s in pkg.layout.sections] == ["hero", "gap"]
    assert [s.placeholder for s in pkg.layout.sections] == [True, False]


@pytest.mark.parametrize("raw, needle", [
    ([], "JSON object"),
    ({"name": "T", "format": 9}, "newer"),
    ({"name": ""}, "name"),
    ({"name": "T", "kind": "content", "layout": {"sections": [
        {"role": "results", "type": "results", "region": "main", "style": {"variant": "grid", "settings": {}}}]}}, "layout"),
])
def test_refused(raw, needle):
    with pytest.raises(TemplateError) as e:
        validate_template(raw)
    assert needle in str(e.value)


def test_look_is_checked_and_css_compiled():
    pkg = validate_template({"name": "T", "look": {
        "accent_color": "#2f6b3a", "theme": {"font": "lora", "background": "#fafaf5"},
        "theme_css": {"lang": "css", "source": ".isp-card__title { font-weight: 700; }"},
        "custom_css": {"lang": "css", "source": ".isp-hero { color: #2f6b3a; }"}}})
    assert pkg.look.theme == {"font": "lora", "background": "#fafaf5"}
    assert "font-weight" in pkg.look.theme_css.compiled
    assert "#2f6b3a" in pkg.look.custom_css.compiled


@pytest.mark.skipif(not os.environ.get("ISP_SASS_BIN"), reason="real Dart Sass only in the backend image")
def test_look_scss_compiled():
    pkg = validate_template({"name": "T", "look": {
        "custom_css": {"lang": "scss", "source": "$g: #2f6b3a;\n.isp-hero { color: $g; }"}}})
    assert "#2f6b3a" in pkg.look.custom_css.compiled and "$g" not in pkg.look.custom_css.compiled


def test_look_without_css_drops_empty_sources():
    pkg = validate_template({"name": "T", "look": {"custom_css": {"lang": "css", "source": "  "}}})
    assert pkg.look.custom_css is None


@pytest.mark.parametrize("look, needle", [
    ({"theme": {"logo_image": "x"}}, "store content"),
    ({"theme": {"nope": 1}}, "unknown"),
    ({"accent_color": "red"}, "accent_color"),
    ({"custom_css": {"lang": "css", "source": "@import url(http://x.test/a.css);"}}, "look.custom_css"),
])
def test_look_refused(look, needle):
    with pytest.raises(TemplateError) as e:
        validate_template({"name": "T", "look": look})
    assert needle in str(e.value)
