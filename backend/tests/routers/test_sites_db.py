# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Sites against a real Postgres, in-process (routers/sites.py + routers/pages.py).
Everything runs in one transaction that is rolled back — including the schema
changes — so nothing is left behind. Skipped without a local Postgres.
"""
from __future__ import annotations

import time
import uuid

import asyncpg
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from isp.routers import pages, sites
from isp.services.infra.pipeline.schema import PIPELINE_DDL, SITE_PAGES_PIPELINE_DDL
from isp.services.infra.sites.schema import SITES_DDL
from tests.routers.test_pages_pipeline import _DSN, _OneConnPool
from tests.routers.test_sites import _sec, _site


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
        await conn.execute(SITES_DDL)
        index_id = uuid.uuid4().hex[:12]
        await conn.execute("INSERT INTO indexes (id, name, description, created_at) VALUES ($1, 'pytest', '', $2)",
                           index_id, str(int(time.time())))

        async def get_pool():
            return _OneConnPool(conn)
        monkeypatch.setattr(pages, "get_pool", get_pool)
        monkeypatch.setattr(sites, "get_pool", get_pool)
        app = FastAPI()
        app.include_router(pages.router, prefix="/v1")
        app.include_router(sites.router, prefix="/v1")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client, index_id
    finally:
        await tx.rollback()
        await conn.close()


async def test_site_flow(env):
    client, index_id = env
    slug = f"pytest-{uuid.uuid4().hex[:8]}"
    res = await client.post("/v1/sites", json=_site(slug))
    assert res.status_code == 201, res.text
    sid = res.json()["id"]
    assert "isp-site-k" in res.json()["config"]["custom_css"]["compiled"]

    home = {"config": {"kind": "content", "site_id": sid, "slug": f"{slug}-home", "page_title": "Home",
                       "layout": {"aside": "hidden", "sections": [_sec("hero", "hero", "lead", "centered", title="Hi")]}}}
    res = await client.post("/v1/pages", json=home)
    assert res.status_code == 201, res.text
    home_id = res.json()["id"]
    search = {"config": {"index_id": index_id, "site_id": sid, "slug": f"{slug}-search",
                         "layout": {"aside": "left", "sections": [_sec("results", "results", "main", "grid")]}}}
    res = await client.post("/v1/pages", json=search)
    assert res.status_code == 201, res.text
    search_id = res.json()["id"]

    dup = {"config": {**home["config"], "slug": f"{slug}-dup",
                      "layout": {"aside": "hidden", "sections": [_sec("header", "header", "top", "logo-left")]}}}
    res = await client.post("/v1/pages", json=dup)
    assert res.status_code == 422 and "header" in str(res.json()["detail"]["problems"])

    # a header that searches needs a search page
    cfg = _site(slug)
    cfg["shared"][0]["style"]["settings"]["search"] = "box"
    res = await client.put(f"/v1/sites/{sid}", json=cfg)
    assert res.status_code == 422 and "no search page" in str(res.json()["detail"]["problems"])
    cfg.update(home_page_id=home_id, search_page_id=search_id)
    res = await client.put(f"/v1/sites/{sid}", json=cfg)
    assert res.status_code == 200, res.text

    res = await client.put(f"/v1/sites/{sid}", json={**cfg, "search_page_id": home_id})
    assert res.status_code == 422 and f"{slug}-home" in str(res.json()["detail"]["problems"])

    pub = (await client.get(f"/v1/sites/{slug}/public")).json()
    assert {p["kind"] for p in pub["pages"]} == {"content", "search"}
    h = (await client.get(f"/v1/sites/{slug}/home/public")).json()
    assert h["page"]["id"] == home_id and h["search_path"] == f"/s/{slug}/{slug}-search"
    assert set(h["search_source"]) == {"index_id"} or set(h["search_source"]) == {"pipeline_id"}
    key1 = h["cache_key"]
    p = (await client.get(f"/v1/sites/{slug}/pages/{slug}-search/public")).json()
    assert p["page"]["id"] == search_id
    assert (await client.get(f"/v1/sites/{slug}/pages/nope/public")).status_code == 404

    # site CSS change → new cache key
    cfg["custom_css"] = {"source": ".isp-card { color: red }"}
    assert (await client.put(f"/v1/sites/{sid}", json=cfg)).status_code == 200
    assert (await client.get(f"/v1/sites/{slug}/home/public")).json()["cache_key"] != key1

    # a content page needs no index
    assert (await client.get(f"/v1/pages/{home_id}")).json()["index_id"] == ""

    assert (await client.delete(f"/v1/sites/{sid}")).status_code == 204
    res = await client.get(f"/v1/pages/{home_id}")
    assert res.status_code == 200 and res.json()["config"]["site_id"] == ""
