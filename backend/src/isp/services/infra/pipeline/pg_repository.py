# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""PipelineRepository on Postgres (tables in ``schema.py``)."""
from __future__ import annotations

import json
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import asdict, fields, replace

import asyncpg

from isp.config import settings

from isp.services.domain.pipeline.errors import InvalidPipeline, SlugTaken
from isp.services.domain.store_scope import ScopeError, pipeline_store
from isp.services.domain.pipeline.models import (
    Pipeline,
    PipelineSettings,
    PipelineSource,
)

_SETTING_NAMES = {f.name for f in fields(PipelineSettings)}
_SOURCE_COLUMNS = "pipeline_id, index_id, label, position, enabled, fixed_filter, card_mapping"


def _json(value) -> dict:
    return json.loads(value) if isinstance(value, str) else dict(value or {})


def settings_from_json(raw) -> PipelineSettings:
    """Unknown keys are dropped and missing ones defaulted, so old rows still load."""
    data = _json(raw)
    return PipelineSettings(**{k: v for k, v in data.items() if k in _SETTING_NAMES})


def source_from_row(row) -> PipelineSource:
    return PipelineSource(
        index_id=row["index_id"], label=row["label"], position=row["position"],
        enabled=row["enabled"], fixed_filter=_json(row["fixed_filter"]),
        card_mapping=_json(row["card_mapping"]),
    )


def pipeline_from_row(row, source_rows) -> Pipeline:
    # Saves store distinct positions; index_id only breaks ties in older rows.
    sources = sorted((source_from_row(r) for r in source_rows), key=lambda s: (s.position, s.index_id))
    return Pipeline(
        id=row["id"], slug=row["slug"], name=row["name"], description=row["description"],
        settings=settings_from_json(row["settings"]), version=row["version"],
        sources=tuple(sources),
    )


class PgPipelineRepository:
    """``get_pool`` returns anything with ``acquire()`` (an asyncpg pool)."""

    def __init__(self, get_pool: Callable[[], Awaitable[asyncpg.Pool]]):
        self._get_pool = get_pool

    async def get(self, ref: str) -> Pipeline | None:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow("SELECT * FROM search_pipelines WHERE id = $1 OR slug = $1", ref)
            if row is None:
                return None
            srcs = await conn.fetch(
                f"SELECT {_SOURCE_COLUMNS} FROM search_pipeline_sources WHERE pipeline_id = $1"
                " ORDER BY position, index_id", row["id"])
        return pipeline_from_row(row, srcs)

    async def list(self) -> list[Pipeline]:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch("SELECT * FROM search_pipelines ORDER BY updated_at DESC")
            srcs = await conn.fetch(f"SELECT {_SOURCE_COLUMNS} FROM search_pipeline_sources ORDER BY position, index_id")
        by_pipeline: dict[str, list] = {}
        for s in srcs:
            by_pipeline.setdefault(s["pipeline_id"], []).append(s)
        return [pipeline_from_row(r, by_pipeline.get(r["id"], [])) for r in rows]

    async def save(self, p: Pipeline) -> Pipeline:
        """Insert or replace the pipeline and all its sources in one transaction."""
        saved = replace(p, version=uuid.uuid4().hex)
        ids = [s.index_id for s in p.sources]
        pool = await self._get_pool()
        async with pool.acquire() as conn, conn.transaction():
            # Store columns exist only with commerce on: off, they are neither read nor written.
            on = settings.commerce_enabled
            stores = {r["id"]: r.get("store_id") for r in await conn.fetch(
                f"SELECT id{', store_id' if on else ''} FROM indexes WHERE id = ANY($1::text[])", ids)}
            missing = [i for i in ids if i not in stores]
            if missing:
                raise InvalidPipeline([f"Unknown source index: {', '.join(missing)}"])
            try:
                store_id = pipeline_store(stores) if on else None    # one store per pipeline
            except ScopeError as e:
                raise InvalidPipeline([e.detail]) from None
            store_col, store_val, store_set = (", store_id", ", $7", ", store_id = EXCLUDED.store_id") if on else ("", "", "")
            try:
                await conn.execute(
                    f"""
                    INSERT INTO search_pipelines (id, slug, name, description, settings, version{store_col})
                    VALUES ($1, $2, $3, $4, $5::jsonb, $6{store_val})
                    ON CONFLICT (id) DO UPDATE SET
                        slug = EXCLUDED.slug, name = EXCLUDED.name,
                        description = EXCLUDED.description, settings = EXCLUDED.settings,
                        version = EXCLUDED.version{store_set}, updated_at = now()
                    """,
                    saved.id, saved.slug, saved.name, saved.description,
                    json.dumps(asdict(saved.settings)), saved.version, *([store_id] if on else []),
                )
            except asyncpg.UniqueViolationError as exc:
                raise SlugTaken(f"Slug '{saved.slug}' is already used by another pipeline") from exc
            await conn.execute("DELETE FROM search_pipeline_sources WHERE pipeline_id = $1", saved.id)
            await conn.executemany(
                f"INSERT INTO search_pipeline_sources ({_SOURCE_COLUMNS}) VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7::jsonb)",
                [(saved.id, s.index_id, s.label, s.position, s.enabled,
                  json.dumps(s.fixed_filter), json.dumps(s.card_mapping)) for s in saved.sources],
            )
        return saved

    async def delete(self, pipeline_id: str) -> bool:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            status = await conn.execute("DELETE FROM search_pipelines WHERE id = $1", pipeline_id)
        return status.endswith(" 1")
