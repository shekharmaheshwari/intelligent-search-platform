# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Custom CSS on Site Builder pages (docs/style.md §4).

Covers:
  - /v1/site-css/preview needs admin auth, compiles, and returns line/column problems
  - saving a page recompiles custom CSS from source; client-sent compiled CSS is dropped
  - rejected CSS blocks the save with 422
"""
from __future__ import annotations


def _config(index_id: str, **over) -> dict:
    cfg = {"index_id": index_id, "page_title": "Pytest CSS"}
    cfg.update(over)
    return {"config": cfg}


async def test_preview_requires_auth(client):
    assert (await client.post("/v1/site-css/preview", json={"source": ".x{}"})).status_code == 401


async def test_preview_compiles(client, auth_headers):
    res = await client.post("/v1/site-css/preview", headers=auth_headers,
                            json={"source": ".isp-card { color: red }", "owner": "site"})
    assert res.status_code == 200, res.text
    assert ".isp-page .isp-card" in res.json()["compiled"]
    assert res.json()["hash"]


async def test_preview_reports_problems(client, auth_headers):
    res = await client.post("/v1/site-css/preview", headers=auth_headers,
                            json={"source": ".a{}\n.b { background: url(https://x.example/a.png) }"})
    assert res.status_code == 422
    problems = res.json()["detail"]["problems"]
    assert problems and problems[0]["line"] == 2


async def test_save_recompiles_and_ignores_client_compiled(client, auth_headers, test_index):
    body = _config(test_index["id"], custom_css={
        "source": ".isp-card { color: red }", "compiled": "body{display:none}", "hash": "forged",
    })
    res = await client.post("/v1/pages", json=body, headers=auth_headers)
    assert res.status_code == 201, res.text
    page = res.json()
    try:
        css = page["config"]["custom_css"]
        assert ".isp-page .isp-card" in css["compiled"]
        assert "display:none" not in css["compiled"] and css["hash"] != "forged"
        public = (await client.get(f"/v1/pages/{page['id']}/public")).json()
        assert public["config"]["custom_css"]["compiled"] == css["compiled"]
    finally:
        await client.delete(f"/v1/pages/{page['id']}", headers=auth_headers)


async def test_save_rejects_bad_css(client, auth_headers, test_index):
    body = _config(test_index["id"], custom_css={"source": "@import url(https://x.example/a.css);"})
    res = await client.post("/v1/pages", json=body, headers=auth_headers)
    assert res.status_code == 422
    assert res.json()["detail"]["problems"]
