# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Product page custom CSS (PdpDesign.custom_css).

Covers:
  - saving a page compiles the product page CSS from source, scoped to .isp-page;
    client-sent compiled CSS is dropped
  - rejected product page CSS blocks the save with 422
"""
from __future__ import annotations


def _config(index_id: str, css: dict) -> dict:
    return {"config": {"index_id": index_id, "page_title": "Pytest PDP CSS",
                       "pdp": {"enabled": True, "custom_css": css}}}


async def test_save_compiles_pdp_css(client, auth_headers, test_index):
    body = _config(test_index["id"], {
        "source": ".pdp-row { gap: 4px }", "compiled": "body{display:none}", "hash": "forged",
    })
    res = await client.post("/v1/pages", json=body, headers=auth_headers)
    assert res.status_code == 201, res.text
    page = res.json()
    try:
        css = page["config"]["pdp"]["custom_css"]
        assert ".isp-page .pdp-row" in css["compiled"]
        assert "display:none" not in css["compiled"] and css["hash"] != "forged"
    finally:
        await client.delete(f"/v1/pages/{page['id']}", headers=auth_headers)


async def test_save_rejects_bad_pdp_css(client, auth_headers, test_index):
    body = _config(test_index["id"], {"source": "@import url(https://x.example/a.css);"})
    res = await client.post("/v1/pages", json=body, headers=auth_headers)
    assert res.status_code == 422
    assert res.json()["detail"]["problems"]


# ── Unit (no server): _with_css compiles page-level and per-tab product page CSS ──

async def test_with_css_compiles_page_and_tab_pdp_css():
    from isp.models.page import PageConfig
    from isp.routers.pages import _with_css

    forged = {"source": ".pdp-cell { gap: 2px }", "compiled": "body{display:none}", "hash": "forged"}
    cfg = PageConfig.model_validate({"index_id": "abc", "pdp": {"enabled": True, "custom_css": forged}})
    out = await _with_css(cfg)
    assert ".isp-page .pdp-cell" in out.pdp.custom_css.compiled
    assert out.pdp.custom_css.hash != "forged"
    assert "display:none" not in out.pdp.custom_css.compiled

    tab_cfg = PageConfig.model_validate({"pipeline_id": "p1", "tabs": {
        "tech": {"pdp": {"enabled": True, "custom_css": forged}}, "home": {}}})
    tabs = (await _with_css(tab_cfg)).tabs
    assert ".isp-page .pdp-cell" in tabs["tech"].pdp.custom_css.compiled
    assert tabs["home"].pdp is None


async def test_with_css_rejects_bad_pdp_css():
    import pytest
    from fastapi import HTTPException
    from isp.models.page import PageConfig
    from isp.routers.pages import _with_css

    cfg = PageConfig.model_validate({"index_id": "abc", "pdp": {"custom_css": {"source": "@import url(https://x.example/a.css);"}}})
    with pytest.raises(HTTPException) as err:
        await _with_css(cfg)
    assert err.value.status_code == 422
