# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
/v1/site-templates — saved page templates.

Covers: admin auth; create → get → list → update → delete; text kept as sample
(also inside columns); layout rules per page kind → 422 with problems; unknown
id → 404; pages remember their template.
"""
from __future__ import annotations

HERO = {"role": "hero", "type": "hero", "region": "lead", "content": {"title": "Hi"},
        "style": {"variant": "centered", "settings": {}}}


def _tpl(name="Pytest template", **over):
    t = {"name": name, "kind": "content", "layout": {"aside": "hidden", "sections": [HERO]}}
    t.update(over)
    return t


async def test_requires_auth(client):
    assert (await client.get("/v1/site-templates")).status_code == 401
    assert (await client.post("/v1/site-templates", json=_tpl())).status_code == 401


async def test_crud_round_trip_and_sample_text(client, auth_headers):
    cols = {"role": "cols", "type": "columns", "region": "main", "style": {"variant": "equal", "settings": {}},
            "children": [[{"id": "c1", "role": "c1", "type": "content", "content": {"markdown": "Hi"},
                           "style": {"variant": "markdown", "settings": {}}}], []]}
    res = await client.post("/v1/site-templates", json=_tpl(layout={"aside": "hidden", "sections": [HERO, cols]}), headers=auth_headers)
    assert res.status_code == 201, res.text
    tid = res.json()["id"]
    try:
        sections = res.json()["package"]["layout"]["sections"]
        assert sections[0]["id"] == "hero" and sections[0]["placeholder"] is True
        assert sections[1]["placeholder"] is False and sections[1]["children"][0][0]["placeholder"] is True
        assert (await client.get(f"/v1/site-templates/{tid}", headers=auth_headers)).json()["name"] == "Pytest template"
        res = await client.put(f"/v1/site-templates/{tid}", json=_tpl(name="Renamed"), headers=auth_headers)
        assert res.status_code == 200 and res.json()["name"] == "Renamed"
        assert any(t["id"] == tid for t in (await client.get("/v1/site-templates", headers=auth_headers)).json())
    finally:
        assert (await client.delete(f"/v1/site-templates/{tid}", headers=auth_headers)).status_code == 204
    assert (await client.get(f"/v1/site-templates/{tid}", headers=auth_headers)).status_code == 404


async def test_layout_rules_by_kind(client, auth_headers):
    results = {"role": "results", "type": "results", "region": "main", "style": {"variant": "grid", "settings": {}}}
    res = await client.post("/v1/site-templates", json=_tpl(layout={"aside": "hidden", "sections": [HERO, results]}), headers=auth_headers)
    assert res.status_code == 422 and res.json()["detail"]["problems"]
    res = await client.post("/v1/site-templates", json=_tpl(kind="search", layout={"aside": "left", "sections": [HERO]}), headers=auth_headers)
    assert res.status_code == 422


async def test_unknown_id_404(client, auth_headers):
    assert (await client.put("/v1/site-templates/nope", json=_tpl(), headers=auth_headers)).status_code == 404
    assert (await client.delete("/v1/site-templates/nope", headers=auth_headers)).status_code == 404


async def test_page_remembers_its_template(client, auth_headers):
    body = {"config": {"kind": "content", "page_title": "From a template", "template_id": "builtin:about",
                       "layout": {"aside": "hidden", "sections": [{**HERO, "id": "hero"}]}}}
    res = await client.post("/v1/pages", json=body, headers=auth_headers)
    assert res.status_code == 201, res.text
    try:
        assert res.json()["config"]["template_id"] == "builtin:about"
    finally:
        await client.delete(f"/v1/pages/{res.json()['id']}", headers=auth_headers)
