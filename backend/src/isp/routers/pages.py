# Copyright 2026 Shekhar Maheshwari & Vipin Mishra
# SPDX-License-Identifier: Apache-2.0

"""
/v1/pages — Site Builder pages.

A page is a storefront search page built on one index: its layout, theme and
search features are a ``PageConfig`` stored as JSON in ``site_pages``. The
Site Builder app (``sitebuilder/``) edits pages through these routes and renders
published pages at ``{SITEBUILDER_URL}/p/{id-or-slug}``.

Auth: every route needs an admin JWT when ``AUTH_ENABLED=true`` — except
``GET /v1/pages/{id}/public``, which the published page calls for shoppers
(whitelisted in ``isp.auth.middleware``).

Pages are addressed by id or slug. Deleting an index deletes its pages.
"""
from __future__ import annotations
import json

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from isp.config import settings
from isp.models.page import CreatePageRequest, PageConfig, PageRecord
from isp.services.infra.database import get_pool

router = APIRouter(prefix="/pages", tags=["site-builder"])

_COLUMNS = "id, index_id, slug, config, created_at, updated_at"


def _to_record(row: asyncpg.Record) -> PageRecord:
    raw = row["config"]
    cfg = PageConfig(**(json.loads(raw) if isinstance(raw, str) else raw))
    return PageRecord(
        id=row["id"],
        index_id=row["index_id"],
        slug=row["slug"] or "",
        config=cfg,
        url=f"{settings.sitebuilder_url.rstrip('/')}/p/{row['id']}",
        created_at=row["created_at"].isoformat() if row["created_at"] else "",
        updated_at=row["updated_at"].isoformat() if row["updated_at"] else "",
    )


async def _require_index(conn: asyncpg.Connection, index_id: str) -> None:
    if not await conn.fetchval("SELECT 1 FROM indexes WHERE id = $1", index_id):
        raise HTTPException(404, f"Index '{index_id}' not found")


def _slug_conflict(cfg: PageConfig) -> HTTPException:
    return HTTPException(409, f"Slug '{cfg.slug}' is already used by another page")


@router.get("", summary="List pages")
async def list_pages(index_id: str | None = Query(None, description="Only pages built on this index")) -> list[PageRecord]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        if index_id:
            rows = await conn.fetch(
                f"SELECT {_COLUMNS} FROM site_pages WHERE index_id = $1 ORDER BY updated_at DESC", index_id,
            )
        else:
            rows = await conn.fetch(f"SELECT {_COLUMNS} FROM site_pages ORDER BY updated_at DESC")
    return [_to_record(r) for r in rows]


@router.post("", summary="Create a page", status_code=201)
async def create_page(body: CreatePageRequest) -> PageRecord:
    cfg = body.config
    pool = await get_pool()
    async with pool.acquire() as conn:
        await _require_index(conn, cfg.index_id)
        try:
            row = await conn.fetchrow(
                f"""
                INSERT INTO site_pages (index_id, slug, config)
                VALUES ($1, $2, $3::jsonb)
                RETURNING {_COLUMNS}
                """,
                cfg.index_id, cfg.slug or None, json.dumps(cfg.model_dump()),
            )
        except asyncpg.UniqueViolationError:
            raise _slug_conflict(cfg)
    return _to_record(row)


@router.get("/{page_id}", summary="Get a page (admin)")
async def get_page(page_id: str) -> PageRecord:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(f"SELECT {_COLUMNS} FROM site_pages WHERE id = $1 OR slug = $1", page_id)
    if not row:
        raise HTTPException(404, f"Page '{page_id}' not found")
    return _to_record(row)


@router.get("/{page_id}/public", summary="Get a published page's config (no auth)")
async def get_public_page(page_id: str) -> PageRecord:
    """Used by the published page itself, so shoppers need no ISP login."""
    return await get_page(page_id)


@router.put("/{page_id}", summary="Update a page")
async def update_page(page_id: str, body: CreatePageRequest) -> PageRecord:
    cfg = body.config
    pool = await get_pool()
    async with pool.acquire() as conn:
        await _require_index(conn, cfg.index_id)
        try:
            row = await conn.fetchrow(
                f"""
                UPDATE site_pages SET index_id = $1, slug = $2, config = $3::jsonb, updated_at = NOW()
                WHERE id = $4 OR slug = $4
                RETURNING {_COLUMNS}
                """,
                cfg.index_id, cfg.slug or None, json.dumps(cfg.model_dump()), page_id,
            )
        except asyncpg.UniqueViolationError:
            raise _slug_conflict(cfg)
    if not row:
        raise HTTPException(404, f"Page '{page_id}' not found")
    return _to_record(row)


@router.delete("/{page_id}", summary="Delete a page", status_code=204, response_class=Response)
async def delete_page(page_id: str) -> Response:
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute("DELETE FROM site_pages WHERE id = $1 OR slug = $1", page_id)
    if result == "DELETE 0":
        raise HTTPException(404, f"Page '{page_id}' not found")
    return Response(status_code=204)
