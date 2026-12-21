# Copyright 2026 Shekhar Maheshwari & Vipin Mishra
# SPDX-License-Identifier: Apache-2.0

"""
/v1/pages — Site Builder pages.

A page is a storefront search page built on one index or one pipeline
(several indexes, a tab each — see ``routers/pipelines.py``): its layout, theme and
search features are a ``PageConfig`` stored as JSON in ``site_pages``. The
Site Builder app (``sitebuilder/``) edits pages through these routes and renders
published pages at ``{SITEBUILDER_URL}/p/{id-or-slug}``.

Auth: every route needs an admin JWT when ``AUTH_ENABLED=true`` — except
``GET /v1/pages/{id}/public``, which the published page calls for shoppers
(whitelisted in ``isp.auth.middleware``).

Pages are addressed by id or slug. Deleting an index or a pipeline deletes its pages.
"""
from __future__ import annotations
import asyncio
import json

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from isp.config import settings
from isp.models.custom_css import compiled_css
from isp.models.page import CreatePageRequest, PageConfig, PageRecord
from isp.models.site import SiteConfig
from isp.services.infra.sites import SiteError, check_page_in_site
from isp.services.infra.database import get_pool

router = APIRouter(prefix="/pages", tags=["site-builder"])

_COLUMNS = "id, index_id, pipeline_id, slug, config, created_at, updated_at"


def _to_record(row: asyncpg.Record) -> PageRecord:
    raw = row["config"]
    cfg = PageConfig(**(json.loads(raw) if isinstance(raw, str) else raw))
    return PageRecord(
        id=row["id"],
        index_id=row["index_id"] or "",
        pipeline_id=row["pipeline_id"] or "",
        slug=row["slug"] or "",
        config=cfg,
        url=f"{settings.sitebuilder_url.rstrip('/')}/p/{row['id']}",
        created_at=row["created_at"].isoformat() if row["created_at"] else "",
        updated_at=row["updated_at"].isoformat() if row["updated_at"] else "",
    )


async def _require_source(conn: asyncpg.Connection, cfg: PageConfig) -> None:
    """The page's index or pipeline must exist (PageConfig guarantees exactly one is set on search pages)."""
    if cfg.kind == "content":
        return
    if cfg.pipeline_id:
        if not await conn.fetchval("SELECT 1 FROM search_pipelines WHERE id = $1", cfg.pipeline_id):
            raise HTTPException(404, f"Pipeline '{cfg.pipeline_id}' not found")
    elif not await conn.fetchval("SELECT 1 FROM indexes WHERE id = $1", cfg.index_id):
        raise HTTPException(404, f"Index '{cfg.index_id}' not found")


def _source_columns(cfg: PageConfig) -> tuple[str | None, str | None]:
    """(index_id, pipeline_id) column values; the unused one is NULL."""
    return (cfg.index_id or None, cfg.pipeline_id or None)


async def _with_css(cfg: PageConfig) -> PageConfig:
    """Compile the page's custom and theme CSS from source; client-sent compiled CSS is never kept."""
    css   = await asyncio.to_thread(compiled_css, cfg.custom_css, "page")
    theme = await asyncio.to_thread(compiled_css, cfg.theme_css, "theme")
    return cfg.model_copy(update={"custom_css": css, "theme_css": theme})


async def _require_site(conn: asyncpg.Connection, page_id: str, cfg: PageConfig) -> None:
    """A page in a site must exist with it composed (shared sections, search destination). 422 with problems."""
    if not cfg.site_id:
        return
    raw = await conn.fetchval("SELECT config FROM sites WHERE id = $1", cfg.site_id)
    if raw is None:
        raise HTTPException(404, f"Site '{cfg.site_id}' not found")
    site = SiteConfig.model_validate(json.loads(raw) if isinstance(raw, str) else raw)
    try:
        check_page_in_site(site, page_id, cfg)
    except SiteError as e:
        raise HTTPException(422, {"message": "The page doesn't fit its site", "problems": e.problems}) from None


def _slug_conflict(cfg: PageConfig) -> HTTPException:
    return HTTPException(409, f"Slug '{cfg.slug}' is already used by another page")


@router.get("", summary="List pages")
async def list_pages(
    index_id: str | None = Query(None, description="Only pages built on this index"),
    pipeline_id: str | None = Query(None, description="Only pages built on this pipeline"),
) -> list[PageRecord]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        if pipeline_id:
            rows = await conn.fetch(
                f"SELECT {_COLUMNS} FROM site_pages WHERE pipeline_id = $1 ORDER BY updated_at DESC", pipeline_id,
            )
        elif index_id:
            rows = await conn.fetch(
                f"SELECT {_COLUMNS} FROM site_pages WHERE index_id = $1 ORDER BY updated_at DESC", index_id,
            )
        else:
            rows = await conn.fetch(f"SELECT {_COLUMNS} FROM site_pages ORDER BY updated_at DESC")
    return [_to_record(r) for r in rows]


@router.post("", summary="Create a page", status_code=201)
async def create_page(body: CreatePageRequest) -> PageRecord:
    cfg = await _with_css(body.config)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await _require_source(conn, cfg)
        await _require_site(conn, "", cfg)
        try:
            row = await conn.fetchrow(
                f"""
                INSERT INTO site_pages (index_id, pipeline_id, slug, config, site_id, kind)
                VALUES ($1, $2, $3, $4::jsonb, $5, $6)
                RETURNING {_COLUMNS}
                """,
                *_source_columns(cfg), cfg.slug or None, json.dumps(cfg.model_dump()), cfg.site_id or None, cfg.kind,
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
    cfg = await _with_css(body.config)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await _require_source(conn, cfg)
        page_key = await conn.fetchval("SELECT id FROM site_pages WHERE id = $1 OR slug = $1", page_id) or page_id
        await _require_site(conn, page_key, cfg)
        try:
            row = await conn.fetchrow(
                f"""
                UPDATE site_pages
                SET index_id = $1, pipeline_id = $2, slug = $3, config = $4::jsonb,
                    site_id = $6, kind = $7, updated_at = NOW()
                WHERE id = $5 OR slug = $5
                RETURNING {_COLUMNS}
                """,
                *_source_columns(cfg), cfg.slug or None, json.dumps(cfg.model_dump()), page_id,
                cfg.site_id or None, cfg.kind,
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
