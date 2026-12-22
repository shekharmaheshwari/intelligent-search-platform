# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
/v1/site-templates — saved page templates: the sections a new page starts with.

Every save is checked by ``validate_template`` (layout rules for its page kind;
text kept as sample text). Pages copy a template when it is applied, so editing
one never changes pages made from it. Admin only.
"""
from __future__ import annotations

import json
from typing import Any

import asyncpg
from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from isp.services.infra.database import get_pool
from isp.services.infra.site_templates import TemplateError, TemplatePackage, validate_template

router = APIRouter(prefix="/site-templates", tags=["site-builder"])

_COLUMNS = "id, name, package, created_at, updated_at"
MAX_PACKAGE_BYTES = 400_000


class TemplateRecord(BaseModel):
    id:         str
    name:       str
    package:    TemplatePackage
    created_at: str = ""
    updated_at: str = ""


def _record(row: asyncpg.Record) -> TemplateRecord:
    raw = row["package"]
    return TemplateRecord(
        id=row["id"], name=row["name"],
        package=TemplatePackage.model_validate(json.loads(raw) if isinstance(raw, str) else raw),
        created_at=row["created_at"].isoformat(), updated_at=row["updated_at"].isoformat(),
    )


async def _checked(raw: Any) -> TemplatePackage:
    if len(json.dumps(raw)) > MAX_PACKAGE_BYTES:
        raise HTTPException(413, f"template is larger than {MAX_PACKAGE_BYTES // 1000} KB")
    try:
        return validate_template(raw)
    except TemplateError as e:
        raise HTTPException(422, {"message": "Template has problems", "problems": e.problems}) from None


@router.get("", summary="List saved templates")
async def list_templates() -> list[TemplateRecord]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(f"SELECT {_COLUMNS} FROM site_templates ORDER BY updated_at DESC")
    return [_record(r) for r in rows]


@router.post("", summary="Save a template", status_code=201)
async def create_template(package: dict[str, Any] = Body(...)) -> TemplateRecord:
    pkg = await _checked(package)
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"INSERT INTO site_templates (name, package) VALUES ($1, $2::jsonb) RETURNING {_COLUMNS}",
            pkg.name, pkg.model_dump_json(),
        )
    return _record(row)


@router.get("/{template_id}", summary="Get a template")
async def get_template(template_id: str) -> TemplateRecord:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(f"SELECT {_COLUMNS} FROM site_templates WHERE id = $1", template_id)
    if not row:
        raise HTTPException(404, f"Template '{template_id}' not found")
    return _record(row)


@router.put("/{template_id}", summary="Update a template")
async def update_template(template_id: str, package: dict[str, Any] = Body(...)) -> TemplateRecord:
    pkg = await _checked(package)
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"""UPDATE site_templates SET name = $1, package = $2::jsonb, updated_at = NOW()
                WHERE id = $3 RETURNING {_COLUMNS}""",
            pkg.name, pkg.model_dump_json(), template_id,
        )
    if not row:
        raise HTTPException(404, f"Template '{template_id}' not found")
    return _record(row)


@router.delete("/{template_id}", summary="Delete a template", status_code=204, response_class=Response)
async def delete_template(template_id: str) -> Response:
    pool = await get_pool()
    async with pool.acquire() as conn:
        done = await conn.execute("DELETE FROM site_templates WHERE id = $1", template_id)
    if done.endswith(" 0"):
        raise HTTPException(404, f"Template '{template_id}' not found")
    return Response(status_code=204)
