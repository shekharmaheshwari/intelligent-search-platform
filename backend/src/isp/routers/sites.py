# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
/v1/sites — Site Builder sites (docs/style.md §6).

A site groups pages (``site_pages.site_id``) under one theme, site CSS and
shared header/footer/announcement, with a home page, a search destination and
a default source for ISP-powered sections. Saving a site re-checks every page
in it as a composed page; a change that would break a page is rejected and
names the page.

Auth: admin routes need an admin JWT; the ``/public`` reads are open (published
sites, whitelisted in ``isp.auth.middleware``).
"""
from __future__ import annotations

import asyncio
import hashlib
import json

import asyncpg
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from isp.config import settings
from isp.models.custom_css import compiled_css
from isp.models.page import PageConfig, PageRecord
from isp.models.site import SiteConfig, SitePageSummary, SiteRecord
from isp.routers.pages import _to_record as page_record
from isp.services.infra.database import get_pool
from isp.services.infra.sites import SiteError, check_site

router = APIRouter(prefix="/sites", tags=["site-builder"])

_COLUMNS = "id, slug, config, created_at, updated_at"
_PAGE_COLUMNS = "id, index_id, pipeline_id, slug, config, created_at, updated_at"


class SitePublic(BaseModel):
    site:  SiteRecord
    pages: list[SitePageSummary]


class SitePagePublic(BaseModel):
    site:      SiteRecord
    page:      PageRecord
    search_path: str = ""     # where the header search goes, "" = no site search
    # The search page's source; a product rail shows "Shop all" only when its source matches.
    search_source: dict[str, str] = Field(default_factory=dict)
    # Changes when anything that shapes the rendered page changes (page, site, CSS).
    cache_key: str


def _record(row: asyncpg.Record) -> SiteRecord:
    raw = row["config"]
    return SiteRecord(
        id=row["id"], slug=row["slug"],
        config=SiteConfig.model_validate(json.loads(raw) if isinstance(raw, str) else raw),
        url=f"{settings.sitebuilder_url.rstrip('/')}/s/{row['slug']}",
        created_at=row["created_at"].isoformat(), updated_at=row["updated_at"].isoformat(),
    )


async def _compiled(cfg: SiteConfig) -> SiteConfig:
    css   = await asyncio.to_thread(compiled_css, cfg.custom_css, "site")
    theme = await asyncio.to_thread(compiled_css, cfg.theme_css, "theme")
    return cfg.model_copy(update={"custom_css": css, "theme_css": theme})


async def _pages_of(conn: asyncpg.Connection, site_id: str) -> list[asyncpg.Record]:
    return await conn.fetch(f"SELECT {_PAGE_COLUMNS} FROM site_pages WHERE site_id = $1 ORDER BY created_at", site_id)


def _check(cfg: SiteConfig, rows: list[asyncpg.Record]) -> None:
    pages = {r["id"]: page_record(r).config for r in rows}
    try:
        check_site(cfg, pages)
    except SiteError as e:
        raise HTTPException(422, {"message": "The site has problems", "problems": e.problems}) from None


def _slug_conflict(cfg: SiteConfig) -> HTTPException:
    return HTTPException(409, f"Slug '{cfg.slug}' is already used by another site")


@router.get("", summary="List sites")
async def list_sites() -> list[SiteRecord]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(f"SELECT {_COLUMNS} FROM sites ORDER BY updated_at DESC")
    return [_record(r) for r in rows]


@router.post("", summary="Create a site", status_code=201)
async def create_site(cfg: SiteConfig) -> SiteRecord:
    cfg = await _compiled(cfg)
    _check(cfg, [])
    pool = await get_pool()
    async with pool.acquire() as conn:
        try:
            row = await conn.fetchrow(
                f"INSERT INTO sites (slug, name, config) VALUES ($1, $2, $3::jsonb) RETURNING {_COLUMNS}",
                cfg.slug, cfg.name, cfg.model_dump_json(),
            )
        except asyncpg.UniqueViolationError:
            raise _slug_conflict(cfg)
    return _record(row)


async def _site_row(conn: asyncpg.Connection, key: str) -> asyncpg.Record:
    row = await conn.fetchrow(f"SELECT {_COLUMNS} FROM sites WHERE id = $1 OR slug = $1", key)
    if not row:
        raise HTTPException(404, f"Site '{key}' not found")
    return row


@router.get("/{site_id}", summary="Get a site (admin)")
async def get_site(site_id: str) -> SiteRecord:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return _record(await _site_row(conn, site_id))


@router.put("/{site_id}", summary="Update a site")
async def update_site(site_id: str, cfg: SiteConfig) -> SiteRecord:
    cfg = await _compiled(cfg)
    pool = await get_pool()
    async with pool.acquire() as conn:
        current = await _site_row(conn, site_id)
        _check(cfg, await _pages_of(conn, current["id"]))
        try:
            row = await conn.fetchrow(
                f"""UPDATE sites SET slug = $1, name = $2, config = $3::jsonb, updated_at = NOW()
                    WHERE id = $4 RETURNING {_COLUMNS}""",
                cfg.slug, cfg.name, cfg.model_dump_json(), current["id"],
            )
        except asyncpg.UniqueViolationError:
            raise _slug_conflict(cfg)
    return _record(row)


@router.delete("/{site_id}", summary="Delete a site (its pages stay, on their own)", status_code=204,
               response_class=Response)
async def delete_site(site_id: str) -> Response:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await _site_row(conn, site_id)
        async with conn.transaction():
            await conn.execute(
                """UPDATE site_pages SET site_id = NULL, config = jsonb_set(config, '{site_id}', '""'::jsonb)
                   WHERE site_id = $1""", row["id"])
            await conn.execute("DELETE FROM sites WHERE id = $1", row["id"])
    return Response(status_code=204)


# ── Published site ───────────────────────────────────────────────────────────

def _summary(r: asyncpg.Record) -> SitePageSummary:
    cfg = page_record(r).config
    return SitePageSummary(id=r["id"], slug=r["slug"] or r["id"], kind=cfg.kind, title=cfg.page_title)


@router.get("/{site_id}/public", summary="A published site and its pages (no auth)")
async def get_public_site(site_id: str) -> SitePublic:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await _site_row(conn, site_id)
        pages = await _pages_of(conn, row["id"])
    return SitePublic(site=_record(row), pages=[_summary(r) for r in pages])


async def _public_page(site_key: str, page_key: str | None) -> SitePagePublic:
    pool = await get_pool()
    async with pool.acquire() as conn:
        site_row = await _site_row(conn, site_key)
        site = _record(site_row)
        rows = await _pages_of(conn, site_row["id"])
    if not rows:
        raise HTTPException(404, "This site has no pages yet")
    by_key = {r["id"]: r for r in rows} | {r["slug"]: r for r in rows if r["slug"]}
    if page_key is None:
        row = by_key.get(site.config.home_page_id) or rows[0]      # no home set (or it left): the first page
    else:
        row = by_key.get(page_key)
        if row is None:
            raise HTTPException(404, f"Page '{page_key}' not found in this site")
    page = page_record(row)
    search = by_key.get(site.config.search_page_id)
    search_path = f"/s/{site.slug}/{search['slug'] or search['id']}" if search else ""
    search_source: dict[str, str] = {}
    if search:
        sp = page_record(search).config
        search_source = {"index_id": sp.index_id} if sp.index_id else {"pipeline_id": sp.pipeline_id}
    key = "|".join([page.updated_at, site.updated_at,
                    *(c.hash if c else "" for c in (site.config.theme_css, site.config.custom_css,
                                                    page.config.theme_css, page.config.custom_css))])
    return SitePagePublic(site=site, page=page, search_path=search_path, search_source=search_source,
                          cache_key=hashlib.sha256(key.encode()).hexdigest()[:20])


@router.get("/{site_id}/home/public", summary="A published site's home page (no auth)")
async def get_public_home(site_id: str) -> SitePagePublic:
    return await _public_page(site_id, None)


@router.get("/{site_id}/pages/{page_id}/public", summary="A published page of a site (no auth)")
async def get_public_site_page(site_id: str, page_id: str) -> SitePagePublic:
    return await _public_page(site_id, page_id)
