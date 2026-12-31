# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Cart page custom CSS is compiled on save like the page's; client-sent compiled CSS is dropped."""
from __future__ import annotations


async def test_save_compiles_cart_page_css(client, auth_headers, test_index):
    body = {"config": {"index_id": test_index["id"], "page_title": "Pytest cart CSS", "cart_page": {
        "custom_css": {"source": ".cart-line { gap: 4px }", "compiled": "body{display:none}", "hash": "forged"}}}}
    res = await client.post("/v1/pages", json=body, headers=auth_headers)
    assert res.status_code == 201, res.text
    page = res.json()
    try:
        css = page["config"]["cart_page"]["custom_css"]
        assert ".isp-page .cart-line" in css["compiled"]
        assert "display:none" not in css["compiled"] and css["hash"] != "forged"
    finally:
        await client.delete(f"/v1/pages/{page['id']}", headers=auth_headers)
