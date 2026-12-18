# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
MCP (Model Context Protocol) server for AI agents.

Exposes read-only search tools at ``POST /mcp`` (Streamable HTTP, API key) and,
for Site Builder pages with "AI agents" turned on, at ``POST /mcp/pages/{id}``
(public, see ``page_access``), so any
MCP-capable agent — Claude, ChatGPT, or a personal shopping agent reaching a
store through an MCP endpoint — can search an index, read details and compare
items. On /mcp the API key selects the index; on /mcp/pages/{id} the page does.

Wiring (main.py):
    from isp import mcp_server
    mcp_server.mount(app)                 # adds /mcp, /mcp/pages/{id}, /agents/pages/{id}
    await mcp_server.start()  / stop()    # in the app lifespan

Environment:
    MCP_ENABLED=false        turn the endpoint off (default: on)
    ISP_PUBLIC_API_URL=https://…   public API origin used in agent URLs (default: request origin)
    MCP_TRUSTED_PROXIES=ip,…  reverse proxies whose X-Real-IP / X-Forwarded-For is trusted
                             for per-client rate limits (default: none)
    MCP_ALLOWED_HOSTS=a,b    optional Host-header allowlist (DNS-rebinding
                             protection) for deployments behind a known domain
"""
from __future__ import annotations

import os
from contextlib import AsyncExitStack

PATH = "/mcp"

_app = None
_inner = None
_stack: AsyncExitStack | None = None


def enabled() -> bool:
    return os.environ.get("MCP_ENABLED", "true").strip().lower() not in {"0", "false", "no", "off"}


def _transport_security():
    from mcp.server.transport_security import TransportSecuritySettings
    hosts = [h.strip() for h in os.environ.get("MCP_ALLOWED_HOSTS", "").split(",") if h.strip()]
    if hosts:
        return TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=hosts)
    # /mcp needs an API key, which a rebinding page cannot supply; /mcp/pages/{id}
    # serves only data the store's public search already shows.
    return TransportSecuritySettings(enable_dns_rebinding_protection=False)


def _inner_app():
    """The MCP Streamable HTTP app shared by both endpoints (built once)."""
    global _inner
    if _inner is None:
        from isp.mcp_server.server import mcp
        _inner = mcp.streamable_http_app(
            streamable_http_path=PATH,
            stateless_http=True,     # no server-side sessions: scales horizontally
            json_response=True,      # plain JSON responses; no long-lived streams needed
            transport_security=_transport_security(),
        )
    return _inner


def asgi_app():
    """``/mcp``: the MCP app behind API-key auth (the key picks the index)."""
    global _app
    if _app is None:
        from isp.mcp_server.auth import ApiKeyMiddleware
        _app = ApiKeyMiddleware(_inner_app())
    return _app


def page_asgi_app():
    """``/mcp/pages/{page_id}``: the MCP app for a Site Builder page with AI agents on."""
    from isp.mcp_server.routes import PageAccessMiddleware
    return PageAccessMiddleware(_inner_app(), PATH)


def mount(app) -> None:
    """Add the MCP endpoints and the page agent-access routes, unless MCP_ENABLED=false."""
    if not enabled():
        return
    from starlette.routing import Route
    from isp.mcp_server.routes import router
    app.router.routes.append(Route(PATH, endpoint=asgi_app()))
    app.router.routes.append(Route(PATH + "/pages/{page_id}", endpoint=page_asgi_app()))
    app.include_router(router)


async def start() -> None:
    """Start the MCP session manager. Call from the app lifespan before serving."""
    global _stack
    if not enabled() or _stack is not None:
        return
    asgi_app()
    from isp.mcp_server.server import mcp
    _stack = AsyncExitStack()
    await _stack.enter_async_context(mcp.session_manager.run())


async def stop() -> None:
    global _stack, _app, _inner
    if _stack is not None:
        await _stack.aclose()
        _stack = None
        # A session manager runs only once; the next mount()/start() builds a fresh app.
        _app = _inner = None
