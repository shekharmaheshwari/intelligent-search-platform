# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Website connector discovery: index one page, or follow links under a parent URL."""

import asyncio

import httpx
import pytest

from isp.models import SitemapConnectorConfig
from isp.services.infra import sitemap_connector as sc
from isp.services.infra import web_discovery as wd

HTML = {"content-type": "text/html; charset=utf-8"}


def page(title, *links, extra=""):
    anchors = "".join(f'<a href="{href}">{href}</a>' for href in links)
    return f"<html><head><title>{title}</title>{extra}</head><body><main>{title} body {anchors}</main></body></html>"


class Site:
    """Fake website; records every request."""

    def __init__(self, routes, robots=None, redirects=None):
        self.routes = routes
        self.robots = robots
        self.redirects = redirects or {}
        self.hits: dict[str, int] = {}

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.hits[url] = self.hits.get(url, 0) + 1
        if url.endswith("/robots.txt"):
            return httpx.Response(200, text=self.robots) if self.robots else httpx.Response(404)
        if url in self.redirects:
            return httpx.Response(301, headers={"location": self.redirects[url]})
        body = self.routes.get(url)
        if body is None:
            return httpx.Response(404)
        if isinstance(body, tuple):          # (content-type, body)
            return httpx.Response(200, headers={"content-type": body[0]}, text=body[1])
        return httpx.Response(200, headers=HTML, text=body)


@pytest.fixture
def use_site(monkeypatch):
    monkeypatch.setattr(sc, "_POLITE_DELAY", 0.0)
    monkeypatch.setattr(wd, "_POLITE_DELAY", 0.0)
    real_client = httpx.AsyncClient

    def install(site):
        monkeypatch.setattr(sc.httpx, "AsyncClient",
                            lambda **kw: real_client(transport=httpx.MockTransport(site), **kw))
        return site

    return install


async def _crawl(cfg):
    docs = []

    async def on_batch(batch):
        docs.extend(batch)

    n = await sc.crawl_batches(cfg, on_batch)
    return n, docs


DOCS = "https://site.test/docs/"
SITE = {
    "https://site.test/docs/": page("Docs home", "intro", "/docs/guide/setup", "/blog/news",
                                     "https://other.test/x", "manual.pdf", "#top", "mailto:a@b.c"),
    "https://site.test/docs/intro": page("Intro", "/docs/", "guide/setup?ref=intro#s2"),
    "https://site.test/docs/guide/setup": page("Setup", "../intro", "/docs/private/keys"),
    "https://site.test/docs/guide/setup?ref=intro": page("Setup again"),
    "https://site.test/docs/private/keys": page("Secret"),
    "https://site.test/blog/news": page("News"),
}


# ── URL rules ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("url, ok", [
    ("https://site.test/docs", True), ("https://site.test/docs/", True), ("https://site.test/docs/a/b", True),
    ("https://site.test/docsy", False), ("https://site.test/blog", False), ("https://other.test/docs/a", False),
])
def test_scope_stays_under_parent_path(url, ok):
    host, prefix = wd.scope_prefix("https://site.test/docs/")
    assert wd.in_scope(url, host, prefix) is ok


def test_whole_site_when_start_is_root():
    host, prefix = wd.scope_prefix("https://site.test")
    assert wd.in_scope("https://site.test/anything/here", host, prefix)


def test_extract_links_normalises_and_skips_non_pages():
    html = page("x", "a", "/b#frag", "c.pdf", "mailto:x@y.z", "javascript:void(0)", "https://o.test/p", "a")
    assert wd.extract_links(html, "https://site.test/docs/") == [
        "https://site.test/docs/a", "https://site.test/b", "https://o.test/p"]


def test_extract_links_honours_nofollow_and_base():
    nofollow = page("x", "a", extra='<meta name="robots" content="index, nofollow">')
    assert wd.extract_links(nofollow, "https://site.test/") == []
    based = page("x", "a", extra='<base href="https://site.test/root/">')
    assert wd.extract_links(based, "https://site.test/docs/") == ["https://site.test/root/a"]


# ── Discovery through the crawler ────────────────────────────────────────────

async def test_follow_links_under_parent_url(use_site):
    site = use_site(Site(SITE, robots="User-agent: *\nDisallow: /docs/private/"))
    cfg = SitemapConnectorConfig(url=DOCS, discovery="links", max_pages=50)
    n, docs = await _crawl(cfg)
    urls = {d["url"] for d in docs}
    assert urls == {"https://site.test/docs/", "https://site.test/docs/intro",
                    "https://site.test/docs/guide/setup", "https://site.test/docs/guide/setup?ref=intro"}
    assert n == 4
    # Not followed: other path, other host, robots-disallowed page, PDF
    assert "https://site.test/blog/news" not in site.hits
    assert "https://site.test/docs/private/keys" not in site.hits
    assert not any("other.test" in u or u.endswith(".pdf") for u in site.hits)
    # Pages downloaded during discovery are not fetched a second time
    assert all(count == 1 for url, count in site.hits.items() if "/docs/" in url)


async def test_max_pages_and_max_depth(use_site):
    use_site(Site(SITE))
    _, docs = await _crawl(SitemapConnectorConfig(url=DOCS, discovery="links", max_pages=2))
    assert len(docs) == 2
    _, docs = await _crawl(SitemapConnectorConfig(url=DOCS, discovery="links", max_depth=0))
    assert [d["url"] for d in docs] == [DOCS]


async def test_exclude_patterns_prune_and_include_patterns_filter(use_site):
    site = use_site(Site(SITE))
    cfg = SitemapConnectorConfig(url=DOCS, discovery="links", exclude_patterns=["/guide/"],
                                 include_patterns=["/intro"])
    _, docs = await _crawl(cfg)
    assert [d["url"] for d in docs] == ["https://site.test/docs/intro"]
    assert not any("/guide/" in u for u in site.hits)         # excluded pages are not even fetched


async def test_redirect_out_of_scope_is_dropped(use_site):
    routes = {DOCS: page("Docs", "moved"), "https://site.test/elsewhere": page("Elsewhere")}
    use_site(Site(routes, redirects={"https://site.test/docs/moved": "https://site.test/elsewhere"}))
    _, docs = await _crawl(SitemapConnectorConfig(url=DOCS, discovery="links"))
    assert [d["url"] for d in docs] == [DOCS]


async def test_start_url_redirect_sets_the_scope(use_site):
    """site.test → www.site.test: crawl the www site instead of returning nothing."""
    www = "https://www.site.test/docs/"
    routes = {www: page("Docs", "intro"), "https://www.site.test/docs/intro": page("Intro")}
    use_site(Site(routes, redirects={DOCS: www}))
    _, docs = await _crawl(SitemapConnectorConfig(url=DOCS, discovery="links"))
    assert [d["url"] for d in docs] == [www, "https://www.site.test/docs/intro"]


def test_malformed_links_are_skipped():
    html = page("Bad", "http://[bad", "https://site.test:99999/x", "ok")
    assert wd.extract_links(html, DOCS) == ["https://site.test/docs/ok"]
    assert wd.normalize("http://[bad") is None


async def test_malformed_links_do_not_hang_the_crawl(use_site):
    links = [f"p{i}" for i in range(6)]
    routes = {DOCS: page("Docs", *links)}
    routes.update({f"{DOCS}{name}": page(name, "http://[bad", "https://[::1", "p0") for name in links})
    use_site(Site(routes))
    _, docs = await asyncio.wait_for(_crawl(SitemapConnectorConfig(url=DOCS, discovery="links")), timeout=10)
    assert len(docs) == 7


async def test_a_failing_page_does_not_stop_discovery(use_site, monkeypatch):
    real = wd.extract_links

    def flaky(html, url):
        if url.endswith("/p1"):
            raise RuntimeError("boom")
        return real(html, url)

    monkeypatch.setattr(wd, "extract_links", flaky)
    routes = {DOCS: page("Docs", "p1", "p2"), f"{DOCS}p1": page("p1"), f"{DOCS}p2": page("p2")}
    use_site(Site(routes))
    _, docs = await asyncio.wait_for(_crawl(SitemapConnectorConfig(url=DOCS, discovery="links")), timeout=10)
    assert {d["url"] for d in docs} >= {DOCS, f"{DOCS}p2"}


async def test_non_html_links_are_not_indexed(use_site):
    routes = {DOCS: page("Docs", "data"), "https://site.test/docs/data": ("application/json", "{}")}
    use_site(Site(routes))
    _, docs = await _crawl(SitemapConnectorConfig(url=DOCS, discovery="links"))
    assert [d["url"] for d in docs] == [DOCS]


async def test_single_page(use_site):
    site = use_site(Site(SITE))
    n, docs = await _crawl(SitemapConnectorConfig(url="https://site.test/docs/intro", discovery="single"))
    assert n == 1 and docs[0]["title"] == "Intro"
    assert site.hits["https://site.test/docs/intro"] == 1
    assert "https://site.test/docs/" not in site.hits           # links are not followed


@pytest.mark.parametrize("mode", ["single", "links"])
async def test_unreachable_start_url_raises(use_site, mode):
    use_site(Site({}))
    with pytest.raises(ValueError, match="Could not fetch page"):
        await _crawl(SitemapConnectorConfig(url="https://site.test/missing", discovery=mode))


async def test_robots_disallowing_start_url_raises(use_site):
    use_site(Site(SITE, robots="User-agent: *\nDisallow: /docs/"))
    with pytest.raises(ValueError, match="robots.txt"):
        await _crawl(SitemapConnectorConfig(url=DOCS, discovery="links"))


async def test_robots_checked_on_where_the_start_url_lands(use_site):
    """Same-host redirect into a disallowed path is refused, not indexed."""
    routes = {"https://site.test/private/start": page("Private")}
    use_site(Site(routes, robots="User-agent: *\nDisallow: /private/",
                  redirects={DOCS: "https://site.test/private/start"}))
    with pytest.raises(ValueError, match="robots.txt"):
        await _crawl(SitemapConnectorConfig(url=DOCS, discovery="links"))


def test_sitemap_is_still_the_default():
    assert SitemapConnectorConfig(url="https://site.test/sitemap.xml").discovery == "sitemap"
