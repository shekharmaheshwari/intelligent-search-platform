# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Read-only tool logic for the MCP server, kept apart from the MCP wiring so it
can be tested without an MCP client.

Design rules for agent tools (see docs/mcp-server.md):
  * Narrow tools that each do one job.
  * Small results: agents pay for every token, so drop embeddings and internal
    fields, and shorten long text in search results.
  * Stable IDs: every later step (details, compare) uses the ``id`` from search.
  * Clear errors: a short message the agent can act on, never a stack trace.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

from mcp.server.mcpserver.exceptions import ToolError as _SdkToolError

from isp.models import SearchRequest
from isp.services.domain import search_service
from isp.services.infra import typesense_client as ts

MAX_RESULTS = 20
MAX_COMPARE = 5
SEARCH_TEXT_LIMIT = 200      # characters per text field in search results
DETAIL_TEXT_LIMIT = 4000     # characters per text field in get_document
MAX_FACET_VALUES = 25

# Fields that are internal to ISP or only useful to the ranking pipeline.
_INTERNAL_FIELDS = {
    "vec", "image_vec", "metadata", "img_ok", "indexed_at", "source_type",
    "images", "aliases", "isp_click_score", "isp_popularity",
}
_MODES = {"hybrid", "lexical", "semantic"}


class ToolError(_SdkToolError):
    """A problem the agent can fix: shown to it as a short message."""


def _is_vector(value: Any) -> bool:
    return isinstance(value, list) and len(value) > 16 and all(isinstance(x, float) for x in value[:16])


def _shorten(value: str, limit: int) -> str:
    return value if len(value) <= limit else value[:limit].rstrip() + "…"


def _metadata(doc: dict) -> dict:
    """Business fields kept in ``metadata`` (a JSON string or dict), e.g. price, stock, specs."""
    raw = doc.get("metadata")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return {}
    return raw if isinstance(raw, dict) else {}


def _shorten_all(value: Any, limit: int) -> Any:
    if isinstance(value, str):
        return _shorten(value, limit)
    if isinstance(value, dict):
        return {k: _shorten_all(v, limit) for k, v in value.items()}
    if isinstance(value, list):
        return [_shorten_all(v, limit) for v in value]
    return value


def slim(doc: dict, text_limit: int) -> dict:
    """Merge metadata fields, drop internal fields and vectors, and shorten long text.

    Some connectors keep business fields (price, stock, specifications) only in
    ``metadata``; they are lifted to the top level. Top-level values win when both exist.
    """
    merged = {**_metadata(doc), **{k: v for k, v in doc.items() if v not in ("", None, [], {})}}
    out: dict[str, Any] = {}
    for key, value in merged.items():
        if key in _INTERNAL_FIELDS or key.startswith("_") or _is_vector(value):
            continue
        if value in ("", None, [], {}):
            continue
        out[key] = _shorten_all(value, text_limit)
    # Many connectors copy description into content; send the text once.
    if "content" in out and out.get("content") == out.get("description"):
        del out["content"]
    return out


def _clean_filters(filters: dict[str, Any] | None) -> dict[str, list[str]]:
    clean: dict[str, list[str]] = {}
    for field, values in (filters or {}).items():
        if not isinstance(field, str) or not field:
            raise ToolError("Filter names must be field names, e.g. {\"category\": [\"fragrances\"]}.")
        if isinstance(values, (str, int, float, bool)):
            values = [values]
        if not isinstance(values, list):
            raise ToolError(f"Filter '{field}' must be a value or a list of values.")
        vals = [str(v) for v in values if str(v).strip()]
        if vals:
            clean[field] = vals
    return clean


def _filterable_fields(meta) -> set[str]:
    if meta.is_external:
        return set()
    return {f for f in ts.get_facet_fields(meta.id) if f not in search_service.FACET_EXCLUDE}


async def search(meta, query: str, filters: dict[str, Any] | None = None,
                 limit: int = 5, page: int = 1, mode: str = "hybrid") -> dict:
    """Hybrid search with exact-match filters. Returns small results with stable IDs."""
    query = (query or "").strip() or "*"
    if mode not in _MODES:
        raise ToolError(f"mode must be one of {sorted(_MODES)}.")
    limit = max(1, min(int(limit or 5), MAX_RESULTS))
    page = max(1, int(page or 1))
    clean = _clean_filters(filters)
    if clean and not meta.is_external:
        allowed = await asyncio.to_thread(_filterable_fields, meta)
        unknown = sorted(set(clean) - allowed)
        if unknown:
            hint = f" Filterable fields: {', '.join(sorted(allowed))}." if allowed else ""
            raise ToolError(f"Unknown filter field(s): {', '.join(unknown)}.{hint} Call list_filters to see values.")
    req = SearchRequest(q=query, page=page, per_page=limit, mode=mode, filters=clean)
    result = await search_service.run_search(meta, req, exclude_vec=True)
    hits = result.get("hits", [])
    return {
        "query": query,
        "filters": clean,
        "found": result.get("found", len(hits)),
        "page": page,
        "results": [slim(h.get("document", {}), SEARCH_TEXT_LIMIT) for h in hits][:limit],
    }


def _retrieve(meta, doc_id: str) -> dict | None:
    if meta.is_external:
        raise ToolError("Document lookup is not available for external indexes; use search instead.")
    return ts.retrieve_document(ts.collection_name(meta.id), str(doc_id))


async def get_document(meta, doc_id: str) -> dict:
    """Full details of one document by the ``id`` returned from search."""
    doc_id = str(doc_id or "").strip()
    if not doc_id:
        raise ToolError("id is required. Use an id returned by search.")
    doc = await asyncio.to_thread(_retrieve, meta, doc_id)
    if not doc:
        raise ToolError(f"No document with id '{doc_id}'. Use an id returned by search.")
    return slim(doc, DETAIL_TEXT_LIMIT)


async def compare(meta, ids: list[str]) -> dict:
    """Line up 2–5 documents field by field, using only indexed data."""
    ids = list(dict.fromkeys(str(i).strip() for i in (ids or []) if str(i).strip()))
    if not 2 <= len(ids) <= MAX_COMPARE:
        raise ToolError(f"Pass between 2 and {MAX_COMPARE} distinct ids from search.")
    docs = await asyncio.gather(*(asyncio.to_thread(_retrieve, meta, i) for i in ids))
    missing = [i for i, d in zip(ids, docs) if not d]
    if missing:
        raise ToolError(f"No document with id(s): {', '.join(missing)}.")
    items = [slim(d, SEARCH_TEXT_LIMIT) for d in docs]
    fields: list[str] = []
    for item in items:
        fields += [f for f in item if f not in fields and f != "id"]
    table = {f: [item.get(f) for item in items] for f in fields}
    differs = [f for f, vals in table.items() if len({str(v) for v in vals}) > 1]
    return {"ids": ids, "fields": table, "fields_that_differ": differs}


async def list_filters(meta) -> dict:
    """Fields an agent can filter on, with their most common values and counts."""
    if meta.is_external:
        return {"filters": {}, "note": "Filters are not listed for external indexes."}

    def _load() -> dict:
        fields = [f for f in ts.get_facet_fields(meta.id) if f not in search_service.FACET_EXCLUDE]
        return ts.get_facets(meta.id, fields) if fields else {}

    facets = await asyncio.to_thread(_load)
    return {
        "filters": {
            field: [{"value": c["value"], "count": c["count"]} for c in counts[:MAX_FACET_VALUES]]
            for field, counts in facets.items() if counts
        },
        "usage": "Pass as search(filters={field: [value, ...]}). Values match exactly; "
                 "several values in one field mean OR, several fields mean AND.",
    }


def describe_index(meta) -> dict:
    """Name and description of the index this API key can read."""
    return {
        "index_id": meta.id,
        "name": meta.name,
        "description": getattr(meta, "description", "") or "",
        "documents": getattr(meta, "doc_count", None),
    }
