# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
HTTP routes for per-page AI agent access (see ``page_access``).

Admin (JWT, under /v1 like other Site Builder routes):
    GET /v1/pages/{page_id}/agents     → switch state, MCP URL, discovery URL
    PUT /v1/pages/{page_id}/agents     → {"enabled": true|false}

Public (no auth):
    GET  /agents/pages/{page_id}       → discovery document (404 unless enabled)
    POST /mcp/pages/{page_id}          → MCP endpoint (PageAccessMiddleware below)
"""
from __future__ import annotations

import os

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from isp.mcp_server import page_access
from isp.mcp_server.auth import SCOPE_KEY, ApiKey, _send_json

router = APIRouter(tags=["AI agents"])


def public_base_url(request: Request) -> str:
    """The API's public base URL: ISP_PUBLIC_API_URL, else the request's (proxy-aware) origin."""
    configured = os.environ.get("ISP_PUBLIC_API_URL", "").strip()
    if configured:
        return configured.rstrip("/")
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{proto.split(',')[0].strip()}://{host.split(',')[0].strip()}"


async def _page_or_404(page_id: str) -> page_access.PageAgentInfo:
    page = await page_access.get_page(page_id)
    if page is None:
        raise HTTPException(404, "Page not found")
    return page


def _state(request: Request, page: page_access.PageAgentInfo) -> dict:
    return {
        "page_id": page.page_id,
        "enabled": page.enabled and page.supported,
        "supported": page.supported,
        "reason": "" if page.supported else
                  "AI agent access is available for single-index pages; pipeline pages are not supported yet.",
        **page_access.urls(public_base_url(request), page),
        "tools": page_access.TOOLS,
        "rate_limit_per_minute": page_access.PAGE_RATE_LIMIT_PER_MINUTE,
    }


class AgentAccessUpdate(BaseModel):
    enabled: bool


@router.get("/v1/pages/{page_id}/agents", summary="AI agent access for a page (admin)")
async def get_agent_access(page_id: str, request: Request) -> dict:
    return _state(request, await _page_or_404(page_id))


@router.put("/v1/pages/{page_id}/agents", summary="Turn AI agent access on or off for a page (admin)")
async def put_agent_access(page_id: str, body: AgentAccessUpdate, request: Request) -> dict:
    page = await _page_or_404(page_id)
    if body.enabled and not page.supported:
        raise HTTPException(400, "AI agent access is available for single-index pages only.")
    await page_access.set_enabled(page.page_id, body.enabled)
    return _state(request, await _page_or_404(page.page_id))


@router.get("/agents/pages/{page_id}", summary="Agent discovery document for a page (public)")
async def agent_discovery(page_id: str, request: Request) -> dict:
    page = await page_access.get_page(page_id, use_cache=True)
    if page is None or not page.enabled or not page.supported:
        raise HTTPException(404, "AI agent access is not enabled for this page")
    from isp.routers.indexes import _resolve_index
    meta = await _resolve_index(page.index_id)
    description = (getattr(meta, "description", "") or "") if meta else ""
    return page_access.discovery_document(public_base_url(request), page, description)


class PageAccessMiddleware:
    """
    ASGI wrapper for ``/mcp/pages/{page_id}``: allows the request only when the
    page has agent access on, rate limits per client IP, scopes tools to the
    page's index, then hands the request to the shared MCP app at ``/mcp``.
    """

    def __init__(self, app, mcp_path: str):
        self.app = app
        self.mcp_path = mcp_path

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        page_ref = (scope.get("path_params") or {}).get("page_id") or scope["path"].rstrip("/").rsplit("/", 1)[-1]
        if scope.get("method") != "OPTIONS":
            page = await page_access.get_page(page_ref, use_cache=True)
            if page is None or not page.enabled or not page.supported:
                await _send_json(send, 404, {"error": "AI agent access is not enabled for this page."})
                return
            headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
            ip = page_access.client_ip(scope, headers)
            if await page_access.rate_limited(ip, page.page_id):
                await _send_json(send, 429, {"error": "Rate limit exceeded. Try again in a minute."},
                                 [(b"retry-after", b"60")])
                return
            scope.setdefault("state", {})[SCOPE_KEY] = ApiKey(f"page:{page.page_id}", page.index_id, "public page")
        scope = {**scope, "path": self.mcp_path, "raw_path": self.mcp_path.encode()}
        await self.app(scope, receive, send)
