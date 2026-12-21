# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Custom CSS pipeline (docs/style.md §4): scoping, namespacing, policy, SCSS bounds."""
import os
import stat
import sys

import pytest

from isp.services.infra.custom_css import CssError, prepare
from isp.services.infra.custom_css import scss as scss_mod


def css(src: str, owner: str = "page") -> str:
    return prepare(src, owner=owner).compiled


def rejected(src: str, lang: str = "css") -> str:
    with pytest.raises(CssError) as e:
        prepare(src, lang=lang)
    return str(e.value)


# ── scoping & namespacing ────────────────────────────────────────────────────

def test_empty_source_compiles_to_nothing():
    assert prepare("   ").compiled == ""


def test_selectors_are_scoped_to_the_page():
    out = css(".isp-card__title { color: red }")
    assert ".isp-page .isp-card__title" in out


def test_root_html_body_map_to_page():
    out = css(":root { --accent: red } html body .x { color: blue } body.dark .y { color: green }")
    assert ".isp-page {" in out or ".isp-page{" in out
    assert ".isp-page .x" in out
    assert ".isp-page.dark .y" in out


def test_selector_lists_scope_each_selector():
    out = css(".a, .b { color: red }")
    assert ".isp-page .a" in out and ".isp-page .b" in out


@pytest.mark.parametrize("owner", ["theme", "site", "page"])
def test_keyframes_are_namespaced_by_owner(owner):
    out = css("@keyframes pop { from { opacity: 0 } to { opacity: 1 } } .x { animation: pop 1s }", owner)
    assert f"@keyframes isp-{owner}-pop" in out
    assert f"isp-{owner}-pop 1s" in out


def test_font_face_family_is_namespaced_and_quoted():
    out = css('@font-face { font-family: "Brand"; src: url(/v1/assets/abc123) format("woff2") }'
              ' .x { font-family: "Brand", serif }')
    assert 'font-family: "isp-page-Brand"' in out
    assert "isp-page-Brand" in out.split("}")[-2]


def test_container_names_are_namespaced():
    out = css(".x { container: cards / inline-size } @container cards (min-width: 400px) { .y { color: red } }")
    assert "isp-page-cards" in out
    assert "@container isp-page-cards" in out


def test_media_supports_and_layer_are_kept():
    out = css("@media (width >= 600px) { .x { color: red } } @supports (display: grid) { .y { display: grid } }")
    assert "@media" in out and "@supports" in out
    assert ".isp-page .x" in out and ".isp-page .y" in out


def test_hash_is_stable():
    assert prepare(".x{color:red}").hash == prepare(".x{color:red}").hash
    assert prepare(".x{color:red}").hash != prepare(".x{color:blue}").hash


# ── policy ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("src", [
    '@import url("https://evil.example/x.css");',
    "@page { margin: 0 }",
    "@namespace svg url(http://www.w3.org/2000/svg);",
])
def test_rejected_at_rules(src):
    rejected(src)


@pytest.mark.parametrize("src", [
    ".x { background: url(https://evil.example/a.png) }",
    ".x { background: url(//evil.example/a.png) }",
    ".x { background: image-set(url(http://evil.example/a.png) 1x) }",
    ".x { background: url(javascript:alert(1)) }",
])
def test_external_urls_are_rejected(src):
    rejected(src)


def test_asset_urls_and_small_data_images_are_allowed():
    out = css(".x { background: url(/v1/assets/abc123) } .y { background: url(data:image/png;base64,AAAA) }")
    assert "/v1/assets/abc123" in out


def test_fonts_must_come_from_assets():
    rejected('@font-face { font-family: "F"; src: url(data:font/woff2;base64,AAAA) }')
    rejected("@font-face { font-family: F; src: url(javascript:a(1)) }")


@pytest.mark.parametrize("src", [
    ".x { behavior: url(/v1/assets/a) }",
    ".x { width: expression(alert(1)) }",
    ".x { padding: env(safe-area-inset-top) }",
    ".x { view-transition-name: hero }",
])
def test_rejected_properties_and_functions(src):
    rejected(src)


@pytest.mark.parametrize("src", [
    '.x::after { content: "</style><script>alert(1)</script>" }',
    '.x::after { content: "\\3c /style>" }',
])
def test_markup_breakouts_are_rejected(src):
    rejected(src)


def test_html_comment_tokens_are_dropped():
    out = css("<!-- .x { color: red } -->")
    assert "<!--" not in out and "-->" not in out and ".isp-page .x" in out


def test_top_level_ampersand_is_rejected():
    rejected("& .x { color: red }")


def test_source_size_limit():
    assert "larger than" in rejected(".x{color:red}" * 5000)


def test_rule_count_limit():
    assert "rules" in rejected("".join(f".r{i}{{color:red}}" for i in range(2100)))


def test_problems_carry_line_numbers():
    with pytest.raises(CssError) as e:
        prepare(".ok { color: red }\n\n.bad { background: url(https://x.example/a.png) }")
    assert any(p.line == 3 for p in e.value.problems)


def test_unknown_lang_and_owner():
    rejected(".x{}", lang="less")
    with pytest.raises(CssError):
        prepare(".x{color:red}", owner="admin")  # type: ignore[arg-type]


# ── SCSS (fake compiler; the real binary only runs in the image) ────────────

def _fake_sass(tmp_path, body: str) -> str:
    path = tmp_path / "sass"
    path.write_text(f"#!{sys.executable}\nimport sys\n{body}\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


@pytest.fixture
def use_sass(monkeypatch):
    def _use(path: str | None):
        monkeypatch.setattr(scss_mod, "SASS_BIN", path or "")
        if path is None:
            monkeypatch.setattr(scss_mod.shutil, "which", lambda _: None)
    return _use


@pytest.mark.parametrize("src", [
    "@use 'theme';",
    '@import "https://evil.example/x";',
    "@forward 'other';",
    "@use sass;",
])
def test_scss_imports_other_than_builtins_are_rejected(src, use_sass, tmp_path):
    use_sass(_fake_sass(tmp_path, "sys.stdout.write('.x{color:red}')"))
    assert "@" in rejected(src, "scss")


def test_scss_builtin_modules_are_allowed(use_sass, tmp_path):
    use_sass(_fake_sass(tmp_path, "sys.stdin.read(); sys.stdout.write('.x { width: 2px; }')"))
    assert ".isp-page .x" in prepare("@use 'sass:math';\n.x { width: math.div(4px, 2) }", lang="scss").compiled


def test_scss_missing_binary(use_sass):
    use_sass(None)
    assert "isn't available" in rejected("$a: red; .x { color: $a }", "scss")


def test_scss_output_goes_through_css_checks(use_sass, tmp_path):
    use_sass(_fake_sass(tmp_path, "sys.stdout.write('.x { background: url(https://evil.example/a.png) }')"))
    rejected(".x { color: red }", "scss")


def test_scss_errors_carry_location(use_sass, tmp_path):
    use_sass(_fake_sass(tmp_path, "sys.stderr.write('Error: Undefined variable.\\n  - 3:12  root stylesheet\\n'); sys.exit(65)"))
    with pytest.raises(CssError) as e:
        prepare("x", lang="scss")
    p = e.value.problems[0]
    assert (p.line, p.column) == (3, 12)
    assert "Undefined variable" in p.message


def test_scss_timeout(use_sass, tmp_path, monkeypatch):
    use_sass(_fake_sass(tmp_path, "import time; time.sleep(5)"))
    monkeypatch.setattr(scss_mod, "TIMEOUT_SECONDS", 0.3)
    assert "longer than" in rejected(".x{}", "scss")


def test_scss_runs_in_empty_dir_with_minimal_env(use_sass, tmp_path, monkeypatch):
    monkeypatch.setenv("ISP_SECRET_PROBE", "nope")
    use_sass(_fake_sass(tmp_path, (
        "import os\n"
        "assert 'ISP_SECRET_PROBE' not in os.environ\n"
        "assert os.listdir('.') == []\n"
        "sys.stdout.write('.ok { color: red }')"
    )))
    assert ".isp-page .ok" in prepare(".x{}", lang="scss").compiled


@pytest.mark.skipif(not os.environ.get("ISP_SASS_BIN"), reason="real Dart Sass only in the backend image")
def test_real_dart_sass_compiles():
    out = prepare("$c: red; .x { .y { color: $c } }", lang="scss").compiled
    assert ".isp-page .x .y" in out
