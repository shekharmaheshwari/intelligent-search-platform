"""Per-page AI agent access: admin switch, discovery document and the public page MCP endpoint."""
import types
from unittest import mock

import httpx
from fastapi import FastAPI

from isp import mcp_server
from isp.mcp_server import page_access

_PROTO = "2025-06-18"
_H = {"accept": "application/json, text/event-stream", "content-type": "application/json",
      "mcp-protocol-version": _PROTO}


def _page(enabled=True, index_id="idx1", pipeline_id=""):
    return page_access.PageAgentInfo(page_id="pg1", slug="gifts", index_id=index_id,
                                     pipeline_id=pipeline_id, title="Anniversary Gifts", enabled=enabled)


class _Store:
    """In-memory stand-in for the site_pages / page_agent_access tables."""
    def __init__(self, page):
        self.page = page

    async def get_page(self, ref, use_cache=False):
        return self.page if ref in (self.page.page_id, self.page.slug) else None

    async def set_enabled(self, page_id, enabled):
        self.page = page_access.PageAgentInfo(**{**self.page.__dict__, "enabled": enabled})


async def _with_app(store, fn):
    app = FastAPI()
    mcp_server.mount(app)
    meta = types.SimpleNamespace(id="idx1", name="Demo Store", description="Gift ideas",
                                 doc_count=194, is_external=False)

    async def resolve_index(index_id):
        assert index_id == "idx1"
        return meta

    async def run_search(meta, req, exclude_vec=False):
        return {"found": 1, "hits": [{"document": {"id": "8", "title": "Dior J'adore", "vec": [0.1] * 32}}]}

    with mock.patch.object(page_access, "get_page", store.get_page), \
         mock.patch.object(page_access, "set_enabled", store.set_enabled), \
         mock.patch.object(page_access, "rate_limited", mock.AsyncMock(return_value=False)), \
         mock.patch("isp.routers.indexes._resolve_index", resolve_index), \
         mock.patch("isp.services.domain.search_service.run_search", run_search):
        await mcp_server.start()
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://shop.test") as c:
                await fn(c)
        finally:
            await mcp_server.stop()


async def test_switch_discovery_and_public_page_endpoint():
    store = _Store(_page(enabled=False))

    async def run(c):
        # Off: no discovery, no MCP
        assert (await c.get("/agents/pages/pg1")).status_code == 404
        r = await c.post("/mcp/pages/pg1", headers=_H, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert r.status_code == 404

        # Admin turns it on
        r = await c.put("/v1/pages/pg1/agents", json={"enabled": True})
        assert r.status_code == 200
        state = r.json()
        assert state["enabled"] is True
        assert state["mcp_url"] == "http://shop.test/mcp/pages/pg1"
        assert state["discovery_url"] == "http://shop.test/agents/pages/pg1"

        # Discovery document (by slug too)
        doc = (await c.get("/agents/pages/gifts")).json()
        assert doc["name"] == "Anniversary Gifts" and doc["description"] == "Gift ideas"
        assert doc["mcp"] == {"url": "http://shop.test/mcp/pages/pg1", "transport": "streamable-http",
                              "auth": "none", "read_only": True, "tools": page_access.TOOLS}

        # Public MCP: no key needed, scoped to the page's index
        r = await c.post("/mcp/pages/pg1", headers=_H, json={
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": "search", "arguments": {"query": "perfume"}}})
        assert r.status_code == 200
        assert r.json()["result"]["structuredContent"]["results"] == [{"id": "8", "title": "Dior J'adore"}]

        # Off again
        await c.put("/v1/pages/pg1/agents", json={"enabled": False})
        r = await c.post("/mcp/pages/pg1", headers=_H, json={"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
        assert r.status_code == 404

    await _with_app(store, run)


async def test_pipeline_pages_are_not_supported():
    store = _Store(_page(enabled=False, index_id="", pipeline_id="pl1"))

    async def run(c):
        state = (await c.get("/v1/pages/pg1/agents")).json()
        assert state["supported"] is False and "pipeline" in state["reason"]
        assert (await c.put("/v1/pages/pg1/agents", json={"enabled": True})).status_code == 400

    await _with_app(store, run)


async def test_unknown_page_is_404():
    async def run(c):
        assert (await c.get("/v1/pages/nope/agents")).status_code == 404
        r = await c.post("/mcp/pages/nope", headers=_H, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert r.status_code == 404

    await _with_app(_Store(_page()), run)


async def test_public_base_url_honours_env(monkeypatch):
    monkeypatch.setenv("ISP_PUBLIC_API_URL", "https://api.shop.example/")

    async def run(c):
        state = (await c.get("/v1/pages/pg1/agents")).json()
        assert state["mcp_url"] == "https://api.shop.example/mcp/pages/pg1"

    await _with_app(_Store(_page()), run)


def test_client_ip_ignores_forwarding_headers_from_untrusted_peers(monkeypatch):
    monkeypatch.delenv("MCP_TRUSTED_PROXIES", raising=False)
    scope = {"client": ("203.0.113.9", 5000)}
    spoof = {"x-real-ip": "1.2.3.4", "x-forwarded-for": "5.6.7.8"}
    assert page_access.client_ip(scope, spoof) == "203.0.113.9"


def test_client_ip_uses_forwarding_headers_from_trusted_proxy(monkeypatch):
    monkeypatch.setenv("MCP_TRUSTED_PROXIES", "10.0.0.2")
    scope = {"client": ("10.0.0.2", 443)}
    assert page_access.client_ip(scope, {"x-real-ip": "198.51.100.7"}) == "198.51.100.7"
    # Client-supplied entries come first; the proxy appends the address it saw.
    assert page_access.client_ip(scope, {"x-forwarded-for": "1.2.3.4, 198.51.100.8"}) == "198.51.100.8"
    assert page_access.client_ip(scope, {}) == "10.0.0.2"


async def test_spoofed_header_does_not_change_rate_limit_identity(monkeypatch):
    monkeypatch.delenv("MCP_TRUSTED_PROXIES", raising=False)
    seen = []

    async def limited(ip, page_id):
        seen.append(ip)
        return False

    store = _Store(_page())

    async def run(c):
        for fake in ("1.1.1.1", "2.2.2.2"):
            await c.post("/mcp/pages/pg1", headers={**_H, "x-real-ip": fake},
                         json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})

    with mock.patch.object(page_access, "rate_limited", limited):
        app = FastAPI()
        mcp_server.mount(app)
        with mock.patch.object(page_access, "get_page", store.get_page):
            await mcp_server.start()
            try:
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=("203.0.113.9", 1)),
                                             base_url="http://shop.test") as c:
                    await run(c)
            finally:
                await mcp_server.stop()
    assert seen == ["203.0.113.9", "203.0.113.9"]
