# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Site Builder pages built on a pipeline: the real pages router against a real
Postgres (DATABASE_URL, or the local dev database), inside one transaction that
is rolled back — including the schema change — so nothing is left behind.
Skipped when no database is reachable.
"""
from __future__ import annotations

import os
import time
import uuid
from contextlib import asynccontextmanager

import asyncpg
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from isp.models.page import PageConfig
from isp.routers import pages
from isp.services.infra.pipeline.schema import PIPELINE_DDL, SITE_PAGES_PIPELINE_DDL
from isp.services.infra.sites.schema import SITES_DDL

_DSN = os.environ.get("DATABASE_URL", "postgresql://isp:isp-dev-password@localhost:5432/isp")


def test_page_config_needs_exactly_one_source():
    assert PageConfig(index_id="i1").pipeline_id == ""
    assert PageConfig(pipeline_id="p1").index_id == ""
    for bad in ({}, {"index_id": "i1", "pipeline_id": "p1"}):
        with pytest.raises(ValidationError, match="index_id or a pipeline_id"):
            PageConfig(**bad)


def test_tab_settings_belong_to_pipeline_pages():
    cfg = PageConfig(pipeline_id="p1", tabs={
        "all":          {"facets": ["brand"]},
        "22ffabfef4d1": {"facets": ["storage", "colour"], "chat": {"enabled": True, "title": "Phone help"}},
        "847bf1f24c72": {},
    })
    assert cfg.tabs["22ffabfef4d1"].chat.title == "Phone help"
    assert cfg.tabs["847bf1f24c72"].facets is None          # None = every facet of that source
    assert cfg.tabs["847bf1f24c72"].chat.enabled is False
    assert PageConfig(index_id="i1").tabs == {}

    for bad, msg in (
        ({"index_id": "i1", "tabs": {"x": {}}}, "only for pages built on a pipeline"),
        ({"pipeline_id": "p1", "tabs": {"all": {"chat": {"enabled": True}}}}, "All tab"),
        ({"pipeline_id": "p1", "tabs": {"bad key!": {}}}, "Invalid tab key"),
        ({"pipeline_id": "p1", "tabs": {f"t{i}": {} for i in range(22)}}, "At most 21"),
    ):
        with pytest.raises(ValidationError, match=msg):
            PageConfig(**bad)


class _OneConnPool:
    def __init__(self, conn):
        self.conn = conn

    @asynccontextmanager
    async def acquire(self):
        yield self.conn


@pytest.fixture
async def env(monkeypatch):
    try:
        conn = await asyncpg.connect(_DSN, timeout=2)
    except (OSError, asyncpg.PostgresError, TimeoutError) as exc:
        pytest.skip(f"no Postgres: {exc}")
    tx = conn.transaction()
    await tx.start()
    try:
        await conn.execute(PIPELINE_DDL)
        await conn.execute(SITE_PAGES_PIPELINE_DDL)
        await conn.execute(SITE_PAGES_PIPELINE_DDL)          # idempotent on restart
        await conn.execute(SITES_DDL)                        # site_id, kind; kind-aware source check
        await conn.execute(SITE_PAGES_PIPELINE_DDL)          # …and the pipeline DDL doesn't undo it
        await conn.execute(SITES_DDL)
        index_id, pipeline_id = uuid.uuid4().hex[:12], uuid.uuid4().hex[:12]
        await conn.execute("INSERT INTO indexes (id, name, description, created_at) VALUES ($1, 'pytest', '', $2)",
                           index_id, str(int(time.time())))
        await conn.execute("INSERT INTO search_pipelines (id, slug, name, version) VALUES ($1, $2, 'Store', 'v1')",
                           pipeline_id, f"pytest-{pipeline_id}")

        async def get_pool():
            return _OneConnPool(conn)
        monkeypatch.setattr(pages, "get_pool", get_pool)
        app = FastAPI()
        app.include_router(pages.router, prefix="/v1")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client, conn, index_id, pipeline_id
    finally:
        await tx.rollback()
        await conn.close()


def _body(**source) -> dict:
    return {"config": {"page_title": "Pytest Store", **source}}


async def test_pipeline_page_round_trip(env):
    client, _conn, index_id, pipeline_id = env
    res = await client.post("/v1/pages", json=_body(pipeline_id=pipeline_id))
    assert res.status_code == 201, res.text
    page = res.json()
    assert (page["pipeline_id"], page["index_id"]) == (pipeline_id, "")
    assert page["config"]["pipeline_id"] == pipeline_id

    # tab settings are stored and returned
    tabs = {"acc": {"facets": ["colour"], "chat": {"enabled": True, "title": "Accessory help"}}}
    res = await client.put(f"/v1/pages/{page['id']}", json=_body(pipeline_id=pipeline_id, tabs=tabs))
    assert res.status_code == 200, res.text
    saved = (await client.get(f"/v1/pages/{page['id']}/public")).json()["config"]["tabs"]["acc"]
    assert (saved["facets"], saved["chat"]["enabled"], saved["chat"]["title"]) == (["colour"], True, "Accessory help")

    listed = (await client.get(f"/v1/pages?pipeline_id={pipeline_id}")).json()
    assert [p["id"] for p in listed] == [page["id"]]

    # switch the page to an index, and back
    res = await client.put(f"/v1/pages/{page['id']}", json=_body(index_id=index_id))
    assert (res.json()["index_id"], res.json()["pipeline_id"]) == (index_id, "")
    res = await client.put(f"/v1/pages/{page['id']}", json=_body(pipeline_id=pipeline_id))
    assert res.json()["pipeline_id"] == pipeline_id


async def test_unknown_pipeline_and_missing_source(env):
    client, *_ = env
    res = await client.post("/v1/pages", json=_body(pipeline_id="nope00000000"))
    assert res.status_code == 404 and "Pipeline" in res.json()["detail"]
    assert (await client.post("/v1/pages", json=_body())).status_code == 422


async def test_index_pages_still_work(env):
    client, _conn, index_id, _ = env
    res = await client.post("/v1/pages", json=_body(index_id=index_id))
    assert res.status_code == 201 and res.json()["pipeline_id"] == ""


async def test_deleting_the_pipeline_deletes_its_pages(env):
    client, conn, _index_id, pipeline_id = env
    page = (await client.post("/v1/pages", json=_body(pipeline_id=pipeline_id))).json()
    await conn.execute("DELETE FROM search_pipelines WHERE id = $1", pipeline_id)
    assert (await client.get(f"/v1/pages/{page['id']}")).status_code == 404


async def test_database_rejects_a_page_with_both_or_neither_source(env):
    _client, conn, index_id, pipeline_id = env
    for idx, pipe in ((index_id, pipeline_id), (None, None)):
        with pytest.raises(asyncpg.CheckViolationError):
            async with conn.transaction():
                await conn.execute(
                    "INSERT INTO site_pages (index_id, pipeline_id, config) VALUES ($1, $2, '{}')", idx, pipe)
