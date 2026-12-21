# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
/v1/sites — sites and their pages.

Covers: admin auth, public reads open; create → add pages → set home/search →
public home/page/search path; composed checks on page save and site save (named
page); content pages without a source; site CSS compiled as site CSS; deleting a
site leaves its pages stand-alone.
"""
from __future__ import annotations
import uuid


def _sec(id_, type_, region, variant, settings=None, **content):
    return {"id": id_, "role": id_, "type": type_, "region": region, "visible": True,
            "content": content, "style": {"variant": variant, "settings": settings or {}}}


def _site(slug, **over):
    s = {"name": "Pytest site", "slug": slug,
         "shared": [_sec("header", "header", "top", "logo-left", {"search": "none"}, logo_text="Shop"),
                    _sec("footer", "footer", "bottom", "simple", text="©")],
         "custom_css": {"source": "@keyframes k { to { opacity: 1 } }"}}
    s.update(over)
    return s


async def test_auth(client):
    assert (await client.get("/v1/sites")).status_code == 401
    assert (await client.post("/v1/sites", json=_site("x"))).status_code == 401
    assert (await client.get("/v1/sites/nope/public")).status_code == 404     # open, just missing


async def test_site_round_trip(client, auth_headers, test_index):
    slug = f"pytest-{uuid.uuid4().hex[:8]}"
    res = await client.post("/v1/sites", json=_site(slug), headers=auth_headers)
    assert res.status_code == 201, res.text
    site = res.json()
    sid = site["id"]
    assert "isp-site-k" in site["config"]["custom_css"]["compiled"]
    pages = []
    try:
        home = {"config": {"kind": "content", "site_id": sid, "slug": f"{slug}-home", "page_title": "Home",
                           "layout": {"aside": "hidden", "sections": [_sec("hero", "hero", "lead", "centered", title="Hi")]}}}
        res = await client.post("/v1/pages", json=home, headers=auth_headers)
        assert res.status_code == 201, res.text
        pages.append(res.json()["id"])
        search = {"config": {"index_id": test_index["id"], "site_id": sid, "slug": f"{slug}-search",
                             "layout": {"aside": "left", "sections": [_sec("results", "results", "main", "grid")]}}}
        res = await client.post("/v1/pages", json=search, headers=auth_headers)
        assert res.status_code == 201, res.text
        pages.append(res.json()["id"])

        # a page that duplicates a shared section is refused
        dup = {"config": {**home["config"], "slug": f"{slug}-dup",
                          "layout": {"aside": "hidden", "sections": [_sec("header", "header", "top", "logo-left")]}}}
        res = await client.post("/v1/pages", json=dup, headers=auth_headers)
        assert res.status_code == 422 and "header" in str(res.json()["detail"]["problems"])

        # set home and search; the header may now search
        cfg = _site(slug, home_page_id=pages[0], search_page_id=pages[1])
        cfg["shared"][0]["style"]["settings"]["search"] = "box"
        res = await client.put(f"/v1/sites/{sid}", json=cfg, headers=auth_headers)
        assert res.status_code == 200, res.text

        # a site change that would break a page names it
        bad = {**cfg, "search_page_id": pages[0]}
        res = await client.put(f"/v1/sites/{sid}", json=bad, headers=auth_headers)
        assert res.status_code == 422 and f"{slug}-home" in str(res.json()["detail"]["problems"])

        pub = (await client.get(f"/v1/sites/{slug}/public")).json()
        assert {p["kind"] for p in pub["pages"]} == {"content", "search"}
        home_pub = (await client.get(f"/v1/sites/{slug}/home/public")).json()
        assert home_pub["page"]["id"] == pages[0]
        assert home_pub["search_path"] == f"/s/{slug}/{slug}-search"
        assert home_pub["cache_key"]
        page_pub = (await client.get(f"/v1/sites/{slug}/pages/{slug}-search/public")).json()
        assert page_pub["page"]["id"] == pages[1]
        assert (await client.get(f"/v1/sites/{slug}/pages/nope/public")).status_code == 404
    finally:
        assert (await client.delete(f"/v1/sites/{sid}", headers=auth_headers)).status_code == 204
    # pages stay, on their own
    for pid in pages:
        res = await client.get(f"/v1/pages/{pid}", headers=auth_headers)
        assert res.status_code == 200 and res.json()["config"]["site_id"] == ""
        await client.delete(f"/v1/pages/{pid}", headers=auth_headers)
