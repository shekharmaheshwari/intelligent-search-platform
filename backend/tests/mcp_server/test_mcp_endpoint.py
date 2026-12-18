"""End-to-end tests of the /mcp endpoint over Streamable HTTP (JSON responses).

The database, index lookup and search backend are mocked; the MCP protocol,
API-key middleware and tool wiring are real.
"""
import types
from unittest import mock

import httpx
from fastapi import FastAPI

from isp import mcp_server
from isp.mcp_server import auth

_PROTO = "2025-06-18"
_HEADERS = {"accept": "application/json, text/event-stream", "content-type": "application/json"}


def _rpc(method, params=None, id=1):
    body = {"jsonrpc": "2.0", "id": id, "method": method}
    if params is not None:
        body["params"] = params
    return body


async def test_mcp_endpoint_end_to_end():
    app = FastAPI()
    mcp_server.mount(app)
    meta = types.SimpleNamespace(id="idx1", name="Demo Store", description="Products",
                                 doc_count=194, is_external=False)

    async def lookup_key(plaintext):
        return auth.ApiKey("k1", "idx1", "agent") if plaintext == "isp_good" else None

    async def resolve_index(index_id):
        assert index_id == "idx1"   # the key, not the agent, picks the index
        return meta

    async def run_search(meta, req, exclude_vec=False):
        return {"found": 1, "hits": [{"document": {"id": "8", "title": "Dior J'adore",
                                                   "price": 89.99, "vec": [0.1] * 32}}]}

    limited = mock.AsyncMock(return_value=False)
    with mock.patch.object(auth, "lookup_key", lookup_key), \
         mock.patch.object(auth, "rate_limited", limited), \
         mock.patch("isp.routers.indexes._resolve_index", resolve_index), \
         mock.patch("isp.services.domain.search_service.run_search", run_search):
        await mcp_server.start()
        try:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
                # No key → 401 with a Bearer challenge
                r = await c.post("/mcp", json=_rpc("tools/list"), headers=_HEADERS)
                assert r.status_code == 401
                assert r.headers["www-authenticate"].startswith("Bearer")

                # Wrong key → 401
                r = await c.post("/mcp", json=_rpc("tools/list"),
                                 headers={**_HEADERS, "authorization": "Bearer isp_bad"})
                assert r.status_code == 401

                h = {**_HEADERS, "x-api-key": "isp_good", "mcp-protocol-version": _PROTO}
                r = await c.post("/mcp", headers=h, json=_rpc("initialize", {
                    "protocolVersion": _PROTO, "capabilities": {},
                    "clientInfo": {"name": "pytest", "version": "1"}}, id=0))
                assert r.status_code == 200
                assert "search" in r.json()["result"]["instructions"].lower()

                r = await c.post("/mcp", headers=h, json=_rpc("tools/list"))
                tools = {t["name"]: t for t in r.json()["result"]["tools"]}
                assert set(tools) == {"describe_index", "list_filters", "search", "get_document", "compare"}
                assert all(t["annotations"]["readOnlyHint"] for t in tools.values())

                r = await c.post("/mcp", headers=h, json=_rpc(
                    "tools/call", {"name": "search", "arguments": {"query": "perfume", "limit": 3}}))
                result = r.json()["result"]
                assert result["isError"] is False
                hit = result["structuredContent"]["results"][0]
                assert hit == {"id": "8", "title": "Dior J'adore", "price": 89.99}

                # Rate limited → 429
                limited.return_value = True
                r = await c.post("/mcp", headers=h, json=_rpc("tools/list"))
                assert r.status_code == 429
        finally:
            await mcp_server.stop()


def test_extract_key_accepts_bearer_and_x_api_key():
    assert auth.extract_key({"authorization": "Bearer isp_abc"}) == "isp_abc"
    assert auth.extract_key({"authorization": "bearer isp_abc"}) == "isp_abc"
    assert auth.extract_key({"x-api-key": "isp_xyz"}) == "isp_xyz"
    assert auth.extract_key({}) is None


def test_mount_respects_mcp_enabled(monkeypatch):
    monkeypatch.setenv("MCP_ENABLED", "false")
    app = FastAPI()
    mcp_server.mount(app)
    assert not any(getattr(r, "path", "") == "/mcp" for r in app.router.routes)
