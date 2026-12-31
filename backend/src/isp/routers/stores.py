# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
/v1/stores — the merchants indexes belong to (admin).

  GET  /v1/stores                     list stores with their indexes
  POST /v1/stores                     add a store
  PUT  /v1/stores/indexes/{index_id}  move an index to a store

An index used by a pipeline can only move together with the pipeline's other
sources (all of a pipeline's sources share a store). Carts already bound to
the old store keep it; new carts follow the index.
"""
from __future__ import annotations

import re
import uuid

from fastapi import APIRouter, HTTPException

from isp.models.store import IndexStoreIn, Store, StoreIn
from isp.services.infra.database import get_pool

router = APIRouter(prefix="/stores", tags=["stores"])


def _slug(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "store"
    return f"{base}-{uuid.uuid4().hex[:6]}"


@router.get("", summary="List stores")
async def list_stores() -> list[Store]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT s.id, s.name, s.created_at, COALESCE(array_agg(i.id ORDER BY i.id) FILTER (WHERE i.id IS NOT NULL), '{}') AS index_ids
                 FROM stores s LEFT JOIN indexes i ON i.store_id = s.id GROUP BY s.id ORDER BY s.created_at""")
    return [Store(id=r["id"], name=r["name"], index_ids=list(r["index_ids"]), created_at=r["created_at"].isoformat()) for r in rows]


@router.post("", status_code=201, summary="Add a store")
async def create_store(body: StoreIn) -> Store:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("INSERT INTO stores (id, name) VALUES ($1, $2) RETURNING id, name, created_at",
                                  _slug(body.name), body.name.strip())
    return Store(id=row["id"], name=row["name"], created_at=row["created_at"].isoformat())


@router.put("/indexes/{index_id}", summary="Move an index to a store")
async def move_index(index_id: str, body: IndexStoreIn) -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn, conn.transaction():
        if not await conn.fetchval("SELECT 1 FROM stores WHERE id = $1", body.store_id):
            raise HTTPException(404, "Store not found")
        if not await conn.fetchval("SELECT 1 FROM indexes WHERE id = $1", index_id):
            raise HTTPException(404, "Index not found")
        shared = await conn.fetchval(
            """SELECT count(*) FROM search_pipeline_sources a
                 JOIN search_pipeline_sources b ON b.pipeline_id = a.pipeline_id AND b.index_id <> a.index_id
                 JOIN indexes i ON i.id = b.index_id
                WHERE a.index_id = $1 AND i.store_id <> $2""", index_id, body.store_id)
        if shared:
            raise HTTPException(409, "This index is in a pipeline with indexes of another store; move them together")
        await conn.execute("UPDATE indexes SET store_id = $2 WHERE id = $1", index_id, body.store_id)
        await conn.execute(
            """UPDATE search_pipelines SET store_id = $2 WHERE id IN
                 (SELECT pipeline_id FROM search_pipeline_sources WHERE index_id = $1)""", index_id, body.store_id)
    return {"index_id": index_id, "store_id": body.store_id}
