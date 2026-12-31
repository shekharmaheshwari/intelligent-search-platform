# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Which store a page, index or pipeline belongs to, read from the database every
time (never from the browser). A page's store is its index's or pipeline's.
"""
from __future__ import annotations

from isp.config import settings
from isp.services.infra.database import get_pool


class ScopeError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


async def page_store(page_id: str) -> tuple[str, str]:
    """(page id, store id) for a page id or slug; 404 when there's no such page."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """SELECT p.id, COALESCE(i.store_id, sp.store_id) AS store_id
                 FROM site_pages p
                 LEFT JOIN indexes i ON i.id = p.index_id
                 LEFT JOIN search_pipelines sp ON sp.id = p.pipeline_id
                WHERE p.id = $1 OR p.slug = $1""", page_id)
    if not row or not row["store_id"]:
        raise ScopeError(404, "Page not found")
    return row["id"], row["store_id"]


async def index_stores(conn, index_ids: list[str]) -> dict[str, str]:
    rows = await conn.fetch("SELECT id, store_id FROM indexes WHERE id = ANY($1::text[])", index_ids)
    return {r["id"]: r["store_id"] for r in rows}


def pipeline_store(stores_by_index: dict[str, str]) -> str:
    """The store a pipeline belongs to, from its sources' stores.

    With commerce on, a page sells from one store, so the sources must share it.
    With commerce off nothing is sold, so mixed stores are allowed (store "default")."""
    found = set(stores_by_index.values())
    if len(found) <= 1:
        return next(iter(found), "default")
    if settings.commerce_enabled:
        raise ScopeError(422, "All of a pipeline's source indexes must belong to the same store")
    return "default"


async def check_pipeline_store(conn, pipeline_id: str, store_id: str) -> None:
    """A pipeline's sources must all be in the pipeline's store (one cart, one payment)."""
    other = await conn.fetchval(
        """SELECT count(*) FROM search_pipeline_sources s JOIN indexes i ON i.id = s.index_id
            WHERE s.pipeline_id = $1 AND i.store_id <> $2""", pipeline_id, store_id)
    if other:
        raise ScopeError(409, "Every index in a pipeline must belong to the pipeline's store")
