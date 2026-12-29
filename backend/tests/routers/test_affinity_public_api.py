# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Public personalisation dimensions: no login, only what recording a view needs."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from isp.auth.middleware import AuthMiddleware
from isp.routers import affinity_public
from isp.routers.affinity_public import public_dimensions

DIMS = [
    {"field": "brand", "enabled": True, "boost": 2.0, "label": "Brand"},
    {"field": "price_tier", "derived_from": "price", "thresholds": {"budget_max": 20, "mid_max": 60},
     "boost": 1.5, "action_key": None},
    {"field": "colour", "action_key": "color", "enabled": True},
    {"field": "sku", "enabled": False},
    {"boost": 1.0},
]


class Meta:
    affinity_dimensions = DIMS


@pytest.fixture
async def api(monkeypatch):
    async def resolve(ref):
        return Meta() if ref == "tech" else None

    monkeypatch.setattr(affinity_public, "_resolve_index", resolve)
    app = FastAPI()
    app.add_middleware(AuthMiddleware)
    app.include_router(affinity_public.router, prefix="/v1")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


def test_keeps_enabled_dimensions_and_only_recording_keys():
    assert public_dimensions(DIMS) == [
        {"field": "brand"},
        {"field": "price_tier", "derived_from": "price", "thresholds": {"budget_max": 20, "mid_max": 60}},
        {"field": "colour", "action_key": "color"},
    ]
    assert public_dimensions(None) == []


async def test_open_without_login(api):
    r = await api.get("/v1/indexes/tech/affinity-dimensions/public")
    assert r.status_code == 200
    assert [d["field"] for d in r.json()["dimensions"]] == ["brand", "price_tier", "colour"]


async def test_unknown_index_is_404(api):
    assert (await api.get("/v1/indexes/nope/affinity-dimensions/public")).status_code == 404


async def test_admin_route_still_needs_login(api):
    assert (await api.get("/v1/indexes/tech/affinity-dimensions")).status_code == 401
