# Copyright 2026 Shekhar Maheshwari & Vipin Mishra
# SPDX-License-Identifier: Apache-2.0

"""
Tests for /v1/pages (Site Builder pages).

Covers:
  - Auth guard on admin routes; the /public read stays open
  - Create → get (by id and slug) → update → list → delete round trip
  - Unknown index → 404; duplicate slug → 409; unknown page → 404
  - Unknown config keys dropped, missing ones defaulted (old pages still load)
  - Deleting the index deletes its pages
"""
from __future__ import annotations
import uuid


def _config(index_id: str, **over) -> dict:
    cfg = {"index_id": index_id, "page_title": "Pytest Store", "slug": ""}
    cfg.update(over)
    return {"config": cfg}


async def _create(client, headers, index_id, **over) -> dict:
    res = await client.post("/v1/pages", json=_config(index_id, **over), headers=headers)
    assert res.status_code == 201, res.text
    return res.json()


# ── Auth ──────────────────────────────────────────────────────────────────────

async def test_admin_routes_require_auth(client):
    assert (await client.get("/v1/pages")).status_code == 401
    assert (await client.post("/v1/pages", json=_config("x"))).status_code == 401
    assert (await client.get("/v1/pages/some-id")).status_code == 401
    assert (await client.put("/v1/pages/some-id", json=_config("x"))).status_code == 401
    assert (await client.delete("/v1/pages/some-id")).status_code == 401


async def test_public_read_needs_no_auth(client, auth_headers, test_index):
    page = await _create(client, auth_headers, test_index["id"])
    try:
        res = await client.get(f"/v1/pages/{page['id']}/public")
        assert res.status_code == 200
        assert res.json()["config"]["page_title"] == "Pytest Store"
        # only GET is public
        assert (await client.put(f"/v1/pages/{page['id']}/public", json=_config(test_index["id"]))).status_code in (401, 405)
    finally:
        await client.delete(f"/v1/pages/{page['id']}", headers=auth_headers)


async def test_public_read_unknown_page_404(client):
    assert (await client.get("/v1/pages/does-not-exist/public")).status_code == 404


# ── CRUD ──────────────────────────────────────────────────────────────────────

async def test_crud_round_trip(client, auth_headers, test_index):
    slug = f"pytest-{uuid.uuid4().hex[:8]}"
    page = await _create(client, auth_headers, test_index["id"], slug=slug)
    pid = page["id"]
    assert page["index_id"] == test_index["id"]
    assert page["slug"] == slug
    assert page["url"].endswith(f"/p/{slug}")   # the slug link when it has one
    assert page["created_at"] and page["updated_at"]

    # by id and by slug
    for key in (pid, slug):
        res = await client.get(f"/v1/pages/{key}", headers=auth_headers)
        assert res.status_code == 200 and res.json()["id"] == pid

    # update
    res = await client.put(f"/v1/pages/{pid}", headers=auth_headers,
                           json=_config(test_index["id"], slug=slug, page_title="Renamed"))
    assert res.status_code == 200
    assert res.json()["config"]["page_title"] == "Renamed"
    assert res.json()["updated_at"] >= page["updated_at"]

    # list, filtered by index
    res = await client.get(f"/v1/pages?index_id={test_index['id']}", headers=auth_headers)
    assert [p["id"] for p in res.json()] == [pid]

    # delete
    assert (await client.delete(f"/v1/pages/{pid}", headers=auth_headers)).status_code == 204
    assert (await client.get(f"/v1/pages/{pid}", headers=auth_headers)).status_code == 404
    assert (await client.delete(f"/v1/pages/{pid}", headers=auth_headers)).status_code == 404


async def test_unknown_index_404(client, auth_headers):
    res = await client.post("/v1/pages", json=_config("no-such-idx"), headers=auth_headers)
    assert res.status_code == 404


async def test_duplicate_slug_409(client, auth_headers, test_index):
    slug = f"pytest-{uuid.uuid4().hex[:8]}"
    first = await _create(client, auth_headers, test_index["id"], slug=slug)
    other = await _create(client, auth_headers, test_index["id"])
    try:
        res = await client.post("/v1/pages", json=_config(test_index["id"], slug=slug), headers=auth_headers)
        assert res.status_code == 409
        res = await client.put(f"/v1/pages/{other['id']}", json=_config(test_index["id"], slug=slug), headers=auth_headers)
        assert res.status_code == 409
    finally:
        for p in (first, other):
            await client.delete(f"/v1/pages/{p['id']}", headers=auth_headers)


async def test_config_defaults_and_unknown_keys(client, auth_headers, test_index):
    page = await _create(client, auth_headers, test_index["id"], not_a_setting=True)
    try:
        cfg = page["config"]
        assert "not_a_setting" not in cfg
        assert cfg["theme"]["page_width"] == "wide"          # defaulted
        assert [b["type"] for b in cfg["blocks"]] == ["nav", "search", "grid", "footer"]
    finally:
        await client.delete(f"/v1/pages/{page['id']}", headers=auth_headers)


async def test_invalid_theme_colour_rejected(client, auth_headers, test_index):
    res = await client.post("/v1/pages", headers=auth_headers,
                            json=_config(test_index["id"], theme={"background": "red;position:fixed"}))
    assert res.status_code == 422


async def test_deleting_index_deletes_its_pages(client, auth_headers, test_index, db):
    page = await _create(client, auth_headers, test_index["id"])
    await db.execute("DELETE FROM indexes WHERE id = $1", test_index["id"])
    assert await db.fetchval("SELECT count(*) FROM site_pages WHERE id = $1", page["id"]) == 0
