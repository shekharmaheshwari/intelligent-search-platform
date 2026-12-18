# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Per-page AI agent access for Site Builder pages.

When a store owner turns on "AI agents" for a published page, shopping agents
(for example a personal agent such as Meta Muse, or Claude/ChatGPT) can search
that page's index through a public, read-only MCP endpoint:

    POST /mcp/pages/{page_id}             MCP (Streamable HTTP), no key needed
    GET  /agents/pages/{page_id}          discovery document for agents

This is the same data a shopper already sees through the page's public search,
so it needs no API key; it is rate limited per client IP instead. Private
agents can still use ``/mcp`` with an index API key.

The on/off switch lives in its own table so the page model is unchanged.
Pipeline (multi-index) pages are not supported yet.
"""
from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass

from cachetools import TTLCache

log = logging.getLogger(__name__)

PAGE_RATE_LIMIT_PER_MINUTE = 60     # per client IP per page
_CACHE_TTL = 15                     # seconds before a switch change takes effect
_cache: TTLCache = TTLCache(maxsize=2048, ttl=_CACHE_TTL)
_table_ready = False

TOOLS = ["describe_index", "list_filters", "search", "get_document", "compare"]


@dataclass(frozen=True)
class PageAgentInfo:
    page_id: str
    slug: str
    index_id: str          # "" for pipeline pages
    pipeline_id: str
    title: str
    enabled: bool

    @property
    def supported(self) -> bool:
        return bool(self.index_id)


async def _ensure_table(conn) -> None:
    global _table_ready
    if _table_ready:
        return
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS page_agent_access (
            page_id     TEXT         PRIMARY KEY REFERENCES site_pages(id) ON DELETE CASCADE,
            enabled     BOOLEAN      NOT NULL DEFAULT false,
            updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
        )
    """)
    _table_ready = True


async def get_page(page_ref: str, *, use_cache: bool = False) -> PageAgentInfo | None:
    """Look a page up by id or slug, with its agent-access switch. None if no such page."""
    if use_cache and page_ref in _cache:
        return _cache[page_ref]
    from isp.services.infra.database import get_pool
    pool = await get_pool()
    async with pool.acquire() as conn:
        await _ensure_table(conn)
        row = await conn.fetchrow(
            """
            SELECT p.id, p.slug, p.index_id, p.pipeline_id, p.config, COALESCE(a.enabled, false) AS enabled
            FROM site_pages p LEFT JOIN page_agent_access a ON a.page_id = p.id
            WHERE p.id = $1 OR p.slug = $1
            LIMIT 1
            """,
            page_ref,
        )
    info = None
    if row:
        cfg = row["config"]
        cfg = json.loads(cfg) if isinstance(cfg, str) else (cfg or {})
        info = PageAgentInfo(
            page_id=row["id"], slug=row["slug"] or "", index_id=row["index_id"] or "",
            pipeline_id=row["pipeline_id"] or "", title=cfg.get("page_title") or "Search",
            enabled=bool(row["enabled"]),
        )
    _cache[page_ref] = info
    return info


async def set_enabled(page_id: str, enabled: bool) -> None:
    from isp.services.infra.database import get_pool
    pool = await get_pool()
    async with pool.acquire() as conn:
        await _ensure_table(conn)
        await conn.execute(
            """
            INSERT INTO page_agent_access (page_id, enabled, updated_at) VALUES ($1, $2, now())
            ON CONFLICT (page_id) DO UPDATE SET enabled = EXCLUDED.enabled, updated_at = now()
            """,
            page_id, enabled,
        )
    _cache.clear()


def _trusted_proxies() -> set[str]:
    return {h.strip() for h in os.environ.get("MCP_TRUSTED_PROXIES", "").split(",") if h.strip()}


def client_ip(scope: dict, headers: dict[str, str]) -> str:
    """The caller's address for rate limiting.

    Uses the TCP peer address. Forwarding headers are honoured only when the peer
    is listed in MCP_TRUSTED_PROXIES (comma-separated IPs of your reverse proxies);
    otherwise any caller could set X-Real-IP / X-Forwarded-For to dodge the limit.
    """
    client = scope.get("client")
    peer = client[0] if client else "unknown"
    if peer not in _trusted_proxies():
        return peer
    real = headers.get("x-real-ip", "").strip()
    if real:
        return real
    forwarded = [p.strip() for p in headers.get("x-forwarded-for", "").split(",") if p.strip()]
    # The last hop was added by our trusted proxy: it is the address that proxy saw.
    return forwarded[-1] if forwarded else peer


async def rate_limited(client_ip: str, page_id: str) -> bool:
    try:
        from isp.services.infra import embedding_service
        redis = await embedding_service._get_redis()
        if redis is None:
            return False
        bucket = f"isp:mcp-page:{page_id}:{client_ip}:{int(time.time() // 60)}"
        n = await redis.incr(bucket)
        if n == 1:
            await redis.expire(bucket, 70)
        return n > PAGE_RATE_LIMIT_PER_MINUTE
    except Exception:
        return False


def urls(base_url: str, page: PageAgentInfo) -> dict:
    """Public URLs for a page's agent access, from the API's public base URL."""
    from isp.config import settings
    base = base_url.rstrip("/")
    return {
        "mcp_url": f"{base}/mcp/pages/{page.page_id}",
        "discovery_url": f"{base}/agents/pages/{page.page_id}",
        "page_url": f"{settings.sitebuilder_url.rstrip('/')}/p/{page.page_id}",
    }


def discovery_document(base_url: str, page: PageAgentInfo, description: str = "") -> dict:
    """What an agent needs to use this store's search: endpoint, transport, auth and limits."""
    u = urls(base_url, page)
    return {
        "type": "isp-agent-access",
        "version": "1",
        "name": page.title,
        "description": description,
        "page": u["page_url"],
        "mcp": {
            "url": u["mcp_url"],
            "transport": "streamable-http",
            "auth": "none",
            "read_only": True,
            "tools": TOOLS,
        },
        "policies": {
            "rate_limit_per_minute": PAGE_RATE_LIMIT_PER_MINUTE,
            "purchases": "Not available through this endpoint. Prices and stock come from the "
                         "last catalogue refresh; confirm them on the store's own checkout.",
        },
    }
