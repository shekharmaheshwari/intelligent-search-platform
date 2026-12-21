# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
/v1/site-themes — the Site Builder theme library (docs/style.md §5).

A theme package is look and layout only. Every save and import is checked by
``isp.services.infra.site_themes.validate_package`` (format, settings, layouts
per page kind, CSS re-prepared as theme CSS). ``POST /validate`` checks an
imported file without saving it. Admin only (not whitelisted in the auth middleware).
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

import asyncpg
from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from isp.services.infra.database import get_pool
from isp.services.infra.site_themes import ThemeError, ThemePackage, validate_package

router = APIRouter(prefix="/site-themes", tags=["site-builder"])

_COLUMNS = "id, name, package, created_at, updated_at"
MAX_PACKAGE_BYTES = 400_000


class ThemeRecord(BaseModel):
    id:         str
    name:       str
    package:    ThemePackage
    created_at: str = ""
    updated_at: str = ""


def _record(row: asyncpg.Record) -> ThemeRecord:
    raw = row["package"]
    return ThemeRecord(
        id=row["id"], name=row["name"],
        package=ThemePackage.model_validate(json.loads(raw) if isinstance(raw, str) else raw),
        created_at=row["created_at"].isoformat(), updated_at=row["updated_at"].isoformat(),
    )


async def _checked(raw: Any) -> ThemePackage:
    if len(json.dumps(raw)) > MAX_PACKAGE_BYTES:
        raise HTTPException(413, f"theme package is larger than {MAX_PACKAGE_BYTES // 1000} KB")
    try:
        # SCSS may run a bounded subprocess; keep it off the event loop.
        return await asyncio.to_thread(validate_package, raw)
    except ThemeError as e:
        raise HTTPException(422, {"message": "Theme package has problems", "problems": e.problems}) from None


@router.post("/validate", summary="Check a theme package without saving it")
async def validate(package: dict[str, Any] = Body(...)) -> ThemePackage:
    return await _checked(package)


@router.get("", summary="List saved themes")
async def list_themes() -> list[ThemeRecord]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(f"SELECT {_COLUMNS} FROM site_themes ORDER BY updated_at DESC")
    return [_record(r) for r in rows]


@router.post("", summary="Save a theme", status_code=201)
async def create_theme(package: dict[str, Any] = Body(...)) -> ThemeRecord:
    pkg = await _checked(package)
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"INSERT INTO site_themes (name, package) VALUES ($1, $2::jsonb) RETURNING {_COLUMNS}",
            pkg.name, pkg.model_dump_json(),
        )
    return _record(row)


@router.get("/{theme_id}", summary="Get a theme")
async def get_theme(theme_id: str) -> ThemeRecord:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(f"SELECT {_COLUMNS} FROM site_themes WHERE id = $1", theme_id)
    if not row:
        raise HTTPException(404, f"Theme '{theme_id}' not found")
    return _record(row)


@router.put("/{theme_id}", summary="Update a theme")
async def update_theme(theme_id: str, package: dict[str, Any] = Body(...)) -> ThemeRecord:
    pkg = await _checked(package)
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"""UPDATE site_themes SET name = $1, package = $2::jsonb, updated_at = NOW()
                WHERE id = $3 RETURNING {_COLUMNS}""",
            pkg.name, pkg.model_dump_json(), theme_id,
        )
    if not row:
        raise HTTPException(404, f"Theme '{theme_id}' not found")
    return _record(row)


@router.delete("/{theme_id}", summary="Delete a theme", status_code=204, response_class=Response)
async def delete_theme(theme_id: str) -> Response:
    pool = await get_pool()
    async with pool.acquire() as conn:
        done = await conn.execute("DELETE FROM site_themes WHERE id = $1", theme_id)
    if done.endswith(" 0"):
        raise HTTPException(404, f"Theme '{theme_id}' not found")
    return Response(status_code=204)
