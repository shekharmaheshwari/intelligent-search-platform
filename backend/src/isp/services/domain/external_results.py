# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Map documents from external (non-ISP) Typesense collections to the ISP
``DocumentItem`` shape.

Used by search, content listing and AI overview. Lives in the domain layer so
services can use it without importing a router.
"""
from __future__ import annotations
import json, logging
from isp.models import IndexMeta

log = logging.getLogger(__name__)


def map_external_doc(raw: dict, meta: IndexMeta) -> dict:
    """Convert a raw Typesense document to the ISP DocumentItem shape."""
    title = str(raw.get(meta.external_title_field) or raw.get("display") or raw.get("title") or raw.get("name") or "")

    # Try to extract a human-readable content string
    content = ""
    # 1. Check for an explicit content / description field
    for f in ("content", "description", "body", "text"):
        val = raw.get(f)
        if val and isinstance(val, str):
            content = val
            break
    # 2. Try to parse metadata JSON (used in catalog write-back path)
    if not content:
        meta_raw = raw.get("metadata")
        if meta_raw:
            try:
                md = json.loads(meta_raw) if isinstance(meta_raw, str) else meta_raw
                content = str(md.get("description") or "")
            except Exception:
                log.debug("Could not parse metadata JSON for content extraction: doc id=%s",
                          raw.get("id"), exc_info=True)
    # 3. Fall back to tags/aliases
    if not content:
        parts = []
        for f in ("aliases", "tags", "segment"):
            v = raw.get(f)
            if isinstance(v, list):
                parts.extend(str(x) for x in v)
        content = " ".join(parts)

    # URL is computed by the extension and stored in metadata.url
    url = ""
    meta_raw = raw.get("metadata")
    if meta_raw:
        try:
            md = json.loads(meta_raw) if isinstance(meta_raw, str) else meta_raw
            url = str(md.get("url") or "")
        except Exception:
            log.debug("Could not parse metadata JSON for url extraction: doc id=%s",
                      raw.get("id"), exc_info=True)
    if not url:
        url = str(raw.get("url") or raw.get("link") or "")

    source_type = str(raw.get("type") or raw.get("source_type") or meta.external_collection)

    doc = {
        "id": str(raw.get("id", "")),
        "title": title[:200],
        "content": content[:1000],
        "url": url,
        "source_type": source_type,
        "indexed_at": int(raw.get("updated_at") or raw.get("indexed_at") or raw.get("created_at") or 0),
    }
    # Pass through all remaining raw fields (e.g. vec, tags, aliases, metadata, popularity)
    for k, v in raw.items():
        if k not in doc:
            doc[k] = v
    return doc


def wrap_external_results(raw: dict, meta: IndexMeta) -> dict:
    """Map every hit in a raw Typesense response to ISP DocumentItem shape."""
    hits = [{"document": map_external_doc(h["document"], meta)} for h in raw.get("hits", [])]
    return {"hits": hits, "found": raw.get("found", 0), "page": raw.get("page", 1)}
