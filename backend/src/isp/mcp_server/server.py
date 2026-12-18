# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
The ISP MCP server: read-only search tools for AI agents.

Agents connect over Streamable HTTP to ``/mcp`` with an ISP API key. The key
selects the index; every tool reads that index only. Nothing here changes data.
"""
from __future__ import annotations

import logging
import time
from typing import Annotated, Any

from mcp.server.mcpserver import Context, MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

from isp.mcp_server import tools
from isp.mcp_server.auth import SCOPE_KEY, ApiKey
from isp.version import isp_version

log = logging.getLogger("isp.mcp")

INSTRUCTIONS = """\
Search tools for one catalogue or content index, selected by your API key.

Suggested flow:
1. describe_index to learn what the index holds.
2. list_filters to see which fields you can filter on and their exact values.
3. search with plain words, and put hard constraints (category, brand, size,
   availability) in filters rather than in the query.
4. get_document for full details of a result, using its id.
5. compare to line up 2-5 results field by field.

All tools are read-only. Prices and stock come from the last index refresh;
confirm them with the merchant before any purchase.
"""

_READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False,
                             idempotent_hint=True, open_world_hint=False)

mcp = MCPServer(
    name="isp",
    title="Intelligent Search Platform",
    instructions=INSTRUCTIONS,
    website_url="https://github.com/shekharmaheshwari/intelligent-search-platform",
    version=isp_version(),
)


def _api_key(ctx: Context) -> ApiKey:
    request = getattr(ctx.request_context, "request", None)
    key = getattr(request, "scope", {}).get("state", {}).get(SCOPE_KEY) if request is not None else None
    if key is None:
        raise tools.ToolError("Missing ISP API key.")
    return key


async def _index(ctx: Context):
    from isp.routers.indexes import _resolve_index
    key = _api_key(ctx)
    meta = await _resolve_index(key.index_id)
    if not meta:
        raise tools.ToolError("The index for this API key no longer exists.")
    return key, meta


async def _call(ctx: Context, name: str, args: dict, fn) -> Any:
    """Run a tool against the key's index and write one audit log line."""
    started = time.perf_counter()
    key, meta = await _index(ctx)
    ok = False
    try:
        result = await fn(meta)
        ok = True
        return result
    finally:
        log.info(
            "mcp tool call tool=%s index=%s key_id=%s ok=%s ms=%d args=%s",
            name, meta.id, key.key_id, ok, (time.perf_counter() - started) * 1000,
            {k: v for k, v in args.items() if v not in (None, "", [], {})},
        )


@mcp.tool(title="Describe index", annotations=_READ_ONLY, structured_output=True)
async def describe_index(ctx: Context) -> dict[str, Any]:
    """Name, description and document count of the index your API key can search.
    Call this first to learn what kind of items the index holds."""
    return await _call(ctx, "describe_index", {}, lambda meta: _sync(tools.describe_index(meta)))


@mcp.tool(title="List filters", annotations=_READ_ONLY, structured_output=True)
async def list_filters(ctx: Context) -> dict[str, Any]:
    """Fields you can filter search on, with their most common exact values and counts.
    Use these values in search(filters=...)."""
    return await _call(ctx, "list_filters", {}, tools.list_filters)


@mcp.tool(title="Search", annotations=_READ_ONLY, structured_output=True)
async def search(
    ctx: Context,
    query: Annotated[str, Field(description='Plain words, e.g. "romantic gift for her" or a product name. Use "*" to browse.')],
    filters: Annotated[dict[str, list[str]] | None, Field(
        description='Exact-match constraints, e.g. {"category": ["fragrances"], "brand": ["Dior"]}. '
                    "Several values in one field mean OR; several fields mean AND. See list_filters.")] = None,
    limit: Annotated[int, Field(ge=1, le=tools.MAX_RESULTS, description="Results per page (1-20).")] = 5,
    page: Annotated[int, Field(ge=1, description="Page number, from 1.")] = 1,
) -> dict[str, Any]:
    """Search the index with hybrid keyword and meaning-based ranking, typo tolerance and synonyms.
    Returns short results with stable ids; use get_document or compare with those ids."""
    args = {"query": query, "filters": filters, "limit": limit, "page": page}
    return await _call(ctx, "search", args,
                       lambda meta: tools.search(meta, query, filters, limit=limit, page=page))


@mcp.tool(title="Get document", annotations=_READ_ONLY, structured_output=True)
async def get_document(
    ctx: Context,
    id: Annotated[str, Field(description="An id returned by search.")],
) -> dict[str, Any]:
    """Full details of one item (all indexed fields), by the id returned from search."""
    return await _call(ctx, "get_document", {"id": id}, lambda meta: tools.get_document(meta, id))


@mcp.tool(title="Compare", annotations=_READ_ONLY, structured_output=True)
async def compare(
    ctx: Context,
    ids: Annotated[list[str], Field(min_length=2, max_length=tools.MAX_COMPARE,
                                    description="2-5 ids returned by search.")],
) -> dict[str, Any]:
    """Line up 2-5 items field by field using only indexed data, and list the fields that differ."""
    return await _call(ctx, "compare", {"ids": ids}, lambda meta: tools.compare(meta, ids))


async def _sync(value):
    return value
