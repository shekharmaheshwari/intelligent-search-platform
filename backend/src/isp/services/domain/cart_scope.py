# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
How carts relate to stores, chosen by COMMERCE_ENABLED.

- Off: ``PlainScope``. Carts have no store, and no store column is read or
  written (with commerce never turned on, those columns don't exist).
- On: ``cart_store_scope.StoreScope`` binds each cart to one store, keeps a
  version for checkout, and splits legacy carts on claim.

cart_service calls these few hooks and nothing else about stores.
"""
from __future__ import annotations

from isp.config import settings


class PlainScope:
    async def store_for_page(self, page_id: str) -> str | None:
        return None

    async def on_create(self, conn, cart_id: str, store: str | None) -> None:
        pass

    async def before_add(self, conn, cart_id: str, cart_store: str | None, store: str | None) -> None:
        pass

    async def changed(self, conn, cart_id: str) -> None:
        pass

    async def claim(self, cart_id: str, page_id: str):
        """No stores: the cart is simply the browser's cart."""
        from isp.models.cart import CartClaim
        from isp.services.domain import cart_service
        return CartClaim(cart=await cart_service.get_cart(cart_id))


def scope() -> PlainScope:
    if settings.commerce_enabled:
        from isp.services.domain.cart_store_scope import StoreScope
        return StoreScope()
    return PlainScope()
