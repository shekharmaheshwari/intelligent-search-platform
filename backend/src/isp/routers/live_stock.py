# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
/v1/indexes/{index_id}/live-stock — where the cart reads an item's real stock
and price (admin only; shoppers reach it only through ``/v1/carts``).

  GET   settings (secrets blanked, ``<field>_saved`` set)
  PUT   save settings (an auth secret sent as null keeps the saved one)
  POST  /test {doc_id} — look one item up now, without the cache
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from isp.models.live_stock import LiveStockTest, LiveStockUpdate
from isp.routers.indexes import _resolve_index
from isp.services.domain import cart_service
from isp.services.domain.cart_service import CartError
from isp.services.infra.live_stock import store
from isp.services.infra.live_stock.lookup import LiveStockUnavailable, lookup

router = APIRouter(tags=["cart"])


async def _index_id(index_id: str) -> str:
    meta = await _resolve_index(index_id)
    if meta is None:
        raise HTTPException(404, "Index not found")
    return meta.id


@router.get("/indexes/{index_id}/live-stock", summary="Get live stock & price settings")
async def get_live_stock(index_id: str) -> dict:
    return await store.get_public(await _index_id(index_id))


@router.put("/indexes/{index_id}/live-stock", summary="Save live stock & price settings")
async def save_live_stock(index_id: str, body: LiveStockUpdate) -> dict:
    if body.source == "rest" and not body.url.strip().startswith(("http://", "https://")):
        raise HTTPException(422, "Enter the inventory API's full URL (https://…)")
    return await store.save(await _index_id(index_id), body)


@router.post("/indexes/{index_id}/live-stock/test", summary="Look one item up with the saved settings")
async def test_live_stock(index_id: str, body: LiveStockTest) -> dict:
    idx = await _index_id(index_id)
    cfg = await store.get_config(idx)
    if cfg.source == "none":
        return {"ok": False, "error": "Choose a source and save first"}
    try:
        meta, doc = await cart_service.fetch_document(idx, body.doc_id)
    except CartError as e:
        return {"ok": False, "error": e.detail}
    try:
        result = await lookup(idx, body.doc_id, doc, cfg, meta.connectors, cart_service.to_cents, use_cache=False)
    except LiveStockUnavailable as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True, "result": result.model_dump()}
