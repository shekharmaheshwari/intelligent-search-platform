# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Find the pages to index on a website without a sitemap.

The website connector (``SitemapConnectorConfig``) normally reads page URLs
from a sitemap. Its ``discovery`` setting adds two other ways to find them:

``single``
    Index just the page at ``cfg.url``.

``links``
    Start at ``cfg.url`` and follow links, breadth first, staying on the same
    host and under the start URL's path ("parent URL"). For a start URL of
    ``https://example.com/docs/`` that is every page under ``/docs/``; for
    ``https://example.com/`` it is the whole site. Stops at ``cfg.max_pages``
    pages or ``cfg.max_depth`` links away from the start.

Discovery has to download pages to read their links, so it keeps the HTML of
the pages it fetched (up to a memory cap) and hands it to the crawler, which
then does not fetch those pages a second time.

Politeness: robots.txt ``Disallow`` rules and ``Crawl-delay`` are honoured,
429/503 answers back off, and only HTML pages are followed. ``exclude_patterns``
are applied while following links (excluded pages are neither indexed nor
followed); ``include_patterns`` are applied by the crawler afterwards, so pages
that only lead to included ones can still be followed.
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
from dataclasses import dataclass, field
from urllib.parse import urldefrag, urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import httpx

log = logging.getLogger(__name__)

MODES = ("sitemap", "links", "single")

_POLITE_DELAY = 0.1                       # seconds each discovery worker waits between requests
_MAX_PARALLEL = 4                         # discovery workers at most (fewer with Crawl-delay)
_CACHE_MAX_BYTES = 64 * 1024 * 1024       # HTML kept for the crawler, so pages aren't fetched twice
_MAX_RETRIES = 3

# Links to files that are never HTML pages.
_SKIP_EXT = re.compile(
    r"\.(?:pdf|zip|gz|tgz|rar|7z|jpe?g|png|gif|webp|svg|ico|bmp|tiff?|mp[34]|m4a|wav|avi|mov|webm|"
    r"css|js|mjs|json|xml|rss|atom|txt|csv|xlsx?|docx?|pptx?|exe|dmg|apk|woff2?|ttf|eot)$",
    re.IGNORECASE,
)
_HREF = re.compile(r"""<a\s[^>]*?href\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.IGNORECASE)
_BASE = re.compile(r"""<base\s[^>]*?href\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.IGNORECASE)
_NOFOLLOW = re.compile(r"""<meta\s[^>]*name\s*=\s*["']robots["'][^>]*content\s*=\s*["'][^"']*nofollow""",
                       re.IGNORECASE)


@dataclass
class Discovery:
    """Pages found, in crawl order, plus the HTML already downloaded for some of them."""
    urls: list[str]
    html: dict[str, str] = field(default_factory=dict)


# ── URL helpers ──────────────────────────────────────────────────────────────

def normalize(url: str) -> str | None:
    """Absolute http(s) URL without fragment, lower-case host, default path "/"; None if not a page link."""
    try:
        parts = urlsplit(urldefrag(url.strip())[0])
        parts.port                                  # raises on a bad port, e.g. "http://x:99999"
    except ValueError:                              # malformed, e.g. "http://[bad"
        return None
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return None
    path = parts.path or "/"
    if _SKIP_EXT.search(path):
        return None
    return urlunsplit((parts.scheme, parts.netloc.lower(), path, parts.query, ""))


def scope_prefix(start_url: str) -> tuple[str, str]:
    """(host, path prefix) that discovered pages must stay under."""
    parts = urlsplit(normalize(start_url) or start_url)
    path = parts.path or "/"
    return parts.netloc.lower(), path


def in_scope(url: str, host: str, prefix: str) -> bool:
    """Same host, and the path is the start path or below it (``/docs`` matches ``/docs/x``, not ``/docsy``)."""
    parts = urlsplit(url)
    if parts.netloc.lower() != host:
        return False
    path = parts.path or "/"
    if prefix in ("", "/") or path == prefix:
        return True
    base = prefix if prefix.endswith("/") else prefix + "/"
    return path.startswith(base) or path == prefix.rstrip("/")


def extract_links(html: str, page_url: str) -> list[str]:
    """Normalised links on a page, in page order, honouring <base href> and meta robots nofollow."""
    if _NOFOLLOW.search(html[:20000]):
        return []
    base = page_url
    if base_match := _BASE.search(html[:20000]):
        try:
            base = urljoin(page_url, next(g for g in base_match.groups() if g is not None))
        except ValueError:
            pass
    out: list[str] = []
    seen: set[str] = set()
    for m in _HREF.finditer(html):
        href = next(g for g in m.groups() if g is not None).strip()
        if not href or href.startswith(("mailto:", "tel:", "javascript:", "data:", "#")):
            continue
        try:
            url = normalize(urljoin(base, href.replace("&amp;", "&")))
        except ValueError:                          # malformed link: skip it
            continue
        if url and url not in seen:
            seen.add(url)
            out.append(url)
    return out


# ── Fetching ─────────────────────────────────────────────────────────────────

async def _robots(client: httpx.AsyncClient, start_url: str) -> RobotFileParser | None:
    parts = urlsplit(start_url)
    try:
        r = await client.get(f"{parts.scheme}://{parts.netloc}/robots.txt", timeout=10)
    except Exception:
        return None
    if r.status_code != 200:
        return None
    rp = RobotFileParser()
    # "Crawl-delay: 0.5" breaks RobotFileParser's int(); round fractional delays up first.
    from isp.services.infra.sitemap_connector import _round_up_crawl_delays
    rp.parse(_round_up_crawl_delays(r.text.splitlines()))
    return rp


async def _fetch_html(client: httpx.AsyncClient, url: str, pause: list[float]) -> tuple[str, str] | None:
    """(final URL, HTML) for an HTML page; None for errors and non-HTML responses."""
    from isp.services.infra.sitemap_connector import _retry_after
    for attempt in range(_MAX_RETRIES + 1):
        while (delay := pause[0] - time.monotonic()) > 0:
            await asyncio.sleep(delay)
        try:
            r = await client.get(url, timeout=15, follow_redirects=True)
        except Exception:
            log.debug("discovery fetch failed for %s", url, exc_info=True)
            return None
        if r.status_code in (429, 503) and attempt < _MAX_RETRIES:
            pause[0] = max(pause[0], time.monotonic() + _retry_after(r, attempt))
            continue
        ctype = r.headers.get("content-type", "").lower()
        if not r.is_success or ("html" not in ctype and ctype):
            return None
        return str(r.url), r.text
    return None


# ── Discovery ────────────────────────────────────────────────────────────────

async def discover(client: httpx.AsyncClient, cfg, ua: str) -> Discovery:
    """
    Page URLs for ``cfg.discovery`` "single" or "links" (see module docstring).

    Raises:
        ValueError: If the start URL is invalid or cannot be fetched as an HTML page.
    """
    start = normalize(cfg.url)
    if not start:
        raise ValueError(f"Not a web page URL: {cfg.url}")
    pause = [0.0]

    if cfg.discovery == "single":
        got = await _fetch_html(client, start, pause)
        if not got:
            raise ValueError(f"Could not fetch page: {cfg.url}")
        return Discovery([start], {start: got[1]})

    robots = await _robots(client, start)
    if robots and not robots.can_fetch(ua, start):
        raise ValueError(f"robots.txt does not allow crawling {cfg.url}")

    # Fetch the start page first and take the scope from where it lands, so a
    # redirect (site.test → www.site.test, /docs → /docs/) doesn't empty the crawl.
    got = await _fetch_html(client, start, pause)
    if not got:
        raise ValueError(f"Could not fetch page: {cfg.url}")
    first = normalize(got[0]) or start
    if urlsplit(first).netloc != urlsplit(start).netloc:
        robots = await _robots(client, first)
    # Check where the start URL landed too, even on the same host (/docs/ → /private/start).
    if robots and not robots.can_fetch(ua, first):
        raise ValueError(f"robots.txt does not allow crawling {first}")
    crawl_delay = robots.crawl_delay(ua) if robots else None
    workers = 1 if crawl_delay else _MAX_PARALLEL
    delay = max(float(crawl_delay or 0), _POLITE_DELAY)

    host, prefix = scope_prefix(first)
    excludes = [p for p in (cfg.exclude_patterns or []) if p]
    max_pages, max_depth = cfg.max_pages, cfg.max_depth

    def allowed(url: str) -> bool:
        return (in_scope(url, host, prefix)
                and not any(p in url for p in excludes)
                and (robots is None or robots.can_fetch(ua, url)))

    found: list[str] = []
    html: dict[str, str] = {}
    cached_bytes = 0
    seen: set[str] = {start, first}
    queue: asyncio.Queue[tuple[str, int]] = asyncio.Queue()

    def add_page(url: str, page: str, depth: int) -> None:
        nonlocal cached_bytes
        found.append(url)
        if cached_bytes + len(page) <= _CACHE_MAX_BYTES:
            html[url] = page
            cached_bytes += len(page)
        if depth < max_depth:
            for link in extract_links(page, url):
                if link not in seen and allowed(link) and len(seen) < max_pages * 3:
                    seen.add(link)
                    queue.put_nowait((link, depth + 1))

    add_page(first, got[1], 0)

    async def worker() -> None:
        while True:
            url, depth = await queue.get()
            try:
                if len(found) >= max_pages:
                    continue
                got = await _fetch_html(client, url, pause)
                if not got:
                    continue
                final = normalize(got[0]) or url
                # A redirect may leave the parent path or land on a page already found.
                if final != url and (not allowed(final) or final in found):
                    continue
                if len(found) < max_pages:
                    add_page(final, got[1], depth)
                await asyncio.sleep(delay)
            except asyncio.CancelledError:
                raise
            except Exception:                       # one bad page must not stop the crawl
                log.warning("discovery skipped %s", url, exc_info=True)
            finally:
                queue.task_done()

    tasks = [asyncio.create_task(worker()) for _ in range(workers)]
    joined = asyncio.create_task(queue.join())
    try:
        # Workers only end by cancellation; if one dies anyway, fail rather than wait forever.
        done, _ = await asyncio.wait([joined, *tasks], return_when=asyncio.FIRST_COMPLETED)
        if joined not in done:
            failed = next(t for t in done if t is not joined)
            raise RuntimeError("Link discovery stopped unexpectedly") from failed.exception()
    finally:
        for t in [joined, *tasks]:
            t.cancel()
        await asyncio.gather(joined, *tasks, return_exceptions=True)

    log.info("Link discovery: %d pages under %s%s (depth ≤ %d)", len(found), host, prefix, max_depth)
    return Discovery(found, html)
