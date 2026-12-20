# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Rollback after a rebuild: serve the collection the last rebuild replaced.

Only available when ``ISP_KEEP_PREVIOUS_COLLECTION=1`` kept one
(services/infra/collection_swap.py).
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, status

from isp.services.domain import index_service
from isp.services.infra import collection_swap, typesense_client as ts

router = APIRouter(prefix="/indexes", tags=["indexes"])


@router.get("/{idx_id}/collection-versions", summary="Live and kept collections of an index")
async def collection_versions(idx_id: str):
    from isp.routers.indexes import _resolve_index
    meta = await _resolve_index(idx_id)
    if not meta:
        raise HTTPException(404, "Index not found")
    live = await asyncio.to_thread(ts.alias_target, meta.id)
    previous = await asyncio.to_thread(collection_swap.previous_version, meta.id)
    return {"live": live or ts.collection_name(meta.id), "previous": previous,
            "keep_previous": collection_swap.keep_previous()}


@router.post("/{idx_id}/rollback-rebuild", summary="Serve the collection the last rebuild replaced")
async def rollback_rebuild(idx_id: str):
    from isp.routers.indexes import _resolve_index
    meta = await _resolve_index(idx_id)
    if not meta:
        raise HTTPException(404, "Index not found")
    current = await index_service.get_status(meta.id)
    if current and current.state in ("running", "queued"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Wait for the running ingest or rebuild to finish")
    try:
        live = await asyncio.to_thread(collection_swap.rollback, meta.id)
    except LookupError as exc:
        raise HTTPException(409, str(exc)) from exc
    docs = await asyncio.to_thread(ts.count_documents, meta.id)
    records = await asyncio.to_thread(ts.record_count, meta.id)
    if records <= docs:
        # The restored collection holds no chunk records: search must not group
        # (a chunked one keeps the current layout marker, the usual case).
        await index_service.merge_chunking(meta.id, {"applied": None})
    await index_service.set_doc_count(meta.id, docs)
    return {"live": live}
