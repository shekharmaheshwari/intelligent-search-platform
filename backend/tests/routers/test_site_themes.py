# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
/v1/site-themes — theme library.

Covers: admin auth; validate without saving; create → get → list → update →
delete; bad packages → 422 with problems; unknown id → 404; page theme_css is
compiled on save as theme CSS.
"""
from __future__ import annotations


def _pkg(name="Pytest theme", **over):
    p = {"format": 1, "name": name, "theme": {"background": "#ffffff"},
         "layouts": {"search": {"aside": "left", "sections": [
             {"role": "results", "type": "results", "region": "main", "style": {"variant": "grid", "settings": {}}}]}}}
    p.update(over)
    return p


async def test_requires_auth(client):
    assert (await client.get("/v1/site-themes")).status_code == 401
    assert (await client.post("/v1/site-themes", json=_pkg())).status_code == 401
    assert (await client.post("/v1/site-themes/validate", json=_pkg())).status_code == 401


async def test_validate_does_not_save(client, auth_headers):
    res = await client.post("/v1/site-themes/validate", json=_pkg(name="Only checked"), headers=auth_headers)
    assert res.status_code == 200, res.text
    assert res.json()["layouts"]["search"]["sections"][0]["id"] == "results"
    names = [t["name"] for t in (await client.get("/v1/site-themes", headers=auth_headers)).json()]
    assert "Only checked" not in names


async def test_bad_package_422(client, auth_headers):
    res = await client.post("/v1/site-themes", json=_pkg(theme={"logo_image": "https://x.example/a.png"}), headers=auth_headers)
    assert res.status_code == 422
    assert res.json()["detail"]["problems"]


async def test_crud_round_trip(client, auth_headers):
    res = await client.post("/v1/site-themes", json=_pkg(), headers=auth_headers)
    assert res.status_code == 201, res.text
    tid = res.json()["id"]
    try:
        assert (await client.get(f"/v1/site-themes/{tid}", headers=auth_headers)).json()["name"] == "Pytest theme"
        res = await client.put(f"/v1/site-themes/{tid}", json=_pkg(name="Renamed"), headers=auth_headers)
        assert res.status_code == 200 and res.json()["name"] == "Renamed"
        assert any(t["id"] == tid for t in (await client.get("/v1/site-themes", headers=auth_headers)).json())
    finally:
        assert (await client.delete(f"/v1/site-themes/{tid}", headers=auth_headers)).status_code == 204
    assert (await client.get(f"/v1/site-themes/{tid}", headers=auth_headers)).status_code == 404


async def test_page_theme_css_compiled_as_theme(client, auth_headers, test_index):
    body = {"config": {"index_id": test_index["id"], "page_title": "Theme CSS",
                       "theme_css": {"source": "@keyframes a { to { opacity: 1 } }", "compiled": "forged"}}}
    res = await client.post("/v1/pages", json=body, headers=auth_headers)
    assert res.status_code == 201, res.text
    try:
        css = res.json()["config"]["theme_css"]["compiled"]
        assert "isp-theme-a" in css and "forged" not in css
    finally:
        await client.delete(f"/v1/pages/{res.json()['id']}", headers=auth_headers)
