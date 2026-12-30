# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Product details page (PDP) data access: sample documents, one product, and
saving the config. Rules live in ``pdp_config``; this module only does I/O.
"""
from __future__ import annotations

import asyncio
import logging
import unicodedata
from urllib.parse import quote

from isp.models import IndexMeta
from isp.services.domain import index_service, pdp_config
from isp.services.infra import typesense_client as ts

log = logging.getLogger(__name__)

SAMPLE_SIZE = 20
MAX_DOC_ID = 512


def valid_doc_id(doc_id: str) -> bool:
    """
    Any id a store might use (spaces, ``+``, ``/``, Unicode), up to 512
    characters. Only control characters and the bare ``.`` / ``..`` path
    segments are refused.
    """
    if not doc_id or len(doc_id) > MAX_DOC_ID or doc_id in (".", ".."):
        return False
    return not any(unicodedata.category(ch) == "Cc" for ch in doc_id)


def _id_filter(doc_id: str) -> str | None:
    """
    A Typesense filter matching exactly this id, or None when it can't be
    written safely. Backticks quote the value, so commas, ``&&``, ``||``,
    brackets and spaces are literal inside; Typesense has no escape for a
    backtick itself, so an id containing one is never put in a filter.
    """
    return None if "`" in doc_id else f"id:=`{doc_id}`"


def _hits(raw: dict) -> list[dict]:
    return [h.get("document") or {} for h in (raw or {}).get("hits") or []]


def _sample_sync(meta: IndexMeta) -> list[dict]:
    if meta.is_external:
        raw = ts.list_documents_external(
            meta.external_collection, meta.external_filter, meta.external_query_by,
            1, SAMPLE_SIZE, exclude_vec=True,
        )
    else:
        raw = ts.list_documents(meta.id, 1, SAMPLE_SIZE, exclude_vec=True)
    return _hits(raw)


async def sample_documents(meta: IndexMeta) -> list[dict]:
    """Up to ``SAMPLE_SIZE`` recent documents, without embeddings ([] on failure)."""
    try:
        return await asyncio.to_thread(_sample_sync, meta)
    except Exception:
        log.warning("pdp: could not read sample documents for index %s", meta.id, exc_info=True)
        return []


def _get_sync(meta: IndexMeta, doc_id: str) -> dict | None:
    client = ts.get_client()
    if meta.is_external:
        # Only documents that belong to this source: AND the source's own filter.
        flt = _id_filter(doc_id)
        if flt is None:
            return None
        if meta.external_filter:
            flt += f" && ({meta.external_filter})"
        raw = client.collections[meta.external_collection].documents.search({
            "q": "*", "query_by": meta.external_query_by or "display",
            "filter_by": flt, "per_page": 1, "exclude_fields": "vec",
        })
        hits = _hits(raw)
        return hits[0] if hits else None
    try:
        # The client puts the id into the URL path as-is: encode it, so "SKU 123",
        # "a/b" and "SKU+123" reach Typesense as that one id.
        doc = client.collections[ts.collection_name(meta.id)].documents[quote(doc_id, safe="")].retrieve()
    except Exception as e:
        if ts._not_found(e):
            return None
        raise
    # A later chunk of a long document is not a product of its own.
    return None if doc.get("chunk_tail") else doc


async def get_document(meta: IndexMeta, doc_id: str) -> dict | None:
    """One document by id, or None when it isn't in this index."""
    if not valid_doc_id(doc_id):
        return None
    return await asyncio.to_thread(_get_sync, meta, doc_id)


async def save_config(meta: IndexMeta, raw: dict) -> dict:
    """Clean and store the config; returns what was stored."""
    cfg = pdp_config.normalise(raw)
    await index_service.set_pdp_config(meta.id, cfg)
    meta.pdp_config = cfg
    return cfg
