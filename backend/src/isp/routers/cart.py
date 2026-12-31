# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
/v1/carts — shopping carts for published Site Builder pages (no ISP login).

The cart id is the only key to a cart, so it is a random UUID kept by the
shopper's browser. Items are priced from the index, never from the request.

  POST   /v1/carts                 create an empty cart (bound to a page's store)
  POST   /v1/carts/{id}/claim      the cart for a page's store (binds or splits a legacy cart)
  GET    /v1/carts/{id}            read it
  POST   /v1/carts/{id}/items      add an item (adds to an existing line)
  PATCH  /v1/carts/{id}/items      set a line's quantity (0 removes it)
  DELETE /v1/carts/{id}/items      remove a line (?index_id=&doc_id=)
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from isp.models.cart import Cart, CartClaim, CartClaimIn, CartCreateIn, CartItemIn, CartQuantityIn
from isp.services.domain import cart_service as carts
from isp.services.domain.cart_service import CartError

router = APIRouter(prefix="/carts", tags=["cart"])


async def _run(coro):
    try:
        return await coro
    except CartError as e:
        raise HTTPException(e.status, e.detail) from None


@router.post("", status_code=201, summary="Create an empty cart")
async def create_cart(body: CartCreateIn | None = None) -> Cart:
    return await _run(carts.create_cart(body.page_id if body else None))


@router.post("/{cart_id}/claim", summary="The cart for a page's store")
async def claim_cart(cart_id: str, body: CartClaimIn) -> CartClaim:
    return await _run(carts.claim_cart(cart_id, body.page_id))


@router.get("/{cart_id}", summary="Get a cart")
async def get_cart(cart_id: str) -> Cart:
    return await _run(carts.get_cart(cart_id))


@router.post("/{cart_id}/items", summary="Add an item to a cart")
async def add_item(cart_id: str, body: CartItemIn) -> Cart:
    return await _run(carts.add_item(cart_id, body.page_id, body.index_id, body.doc_id, body.quantity))


@router.patch("/{cart_id}/items", summary="Set an item's quantity (0 removes it)")
async def set_quantity(cart_id: str, body: CartQuantityIn) -> Cart:
    return await _run(carts.set_quantity(cart_id, body.index_id, body.doc_id, body.quantity))


@router.delete("/{cart_id}/items", summary="Remove an item from a cart")
async def remove_item(cart_id: str, index_id: str = Query(..., max_length=64),
                      doc_id: str = Query(..., max_length=256)) -> Cart:
    return await _run(carts.remove_item(cart_id, index_id, doc_id))
