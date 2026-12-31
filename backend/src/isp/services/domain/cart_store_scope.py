# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Carts and stores, used only with commerce on (see cart_scope.py).

A cart belongs to one store: bound when created for a page, or when its first
item is added. Every change bumps ``carts.version`` so checkout can tell one
cart state from the next. A legacy cart holding several stores' items is split
on claim, one cart per store.
"""
from __future__ import annotations

from isp.models.cart import CartClaim
from isp.services.domain import cart_service as carts
from isp.services.domain.cart_scope import PlainScope
from isp.services.domain.cart_service import CartError
from isp.services.domain.store_scope import ScopeError, page_store


async def _page_store(page_id: str) -> tuple[str, str]:
    try:
        return await page_store(page_id)
    except ScopeError as e:
        raise CartError(e.status, e.detail) from None


class StoreScope(PlainScope):
    async def store_for_page(self, page_id: str) -> str | None:
        return (await _page_store(page_id))[1]

    async def on_create(self, conn, cart_id: str, store: str | None) -> None:
        if store:
            await conn.execute("UPDATE carts SET store_id = $2 WHERE id = $1", cart_id, store)

    async def before_add(self, conn, cart_id: str, cart_store: str | None, store: str | None) -> None:
        """The cart must be this store's; an unbound cart is bound when all its lines are from it."""
        if cart_store == store:
            return
        if cart_store:
            raise CartError(409, "This cart belongs to another store")
        other = await conn.fetchval(
            """SELECT count(*) FROM cart_items ci JOIN indexes i ON i.id = ci.index_id
                WHERE ci.cart_id = $1 AND i.store_id <> $2""", cart_id, store)
        if other:
            raise CartError(409, "This cart holds items from another store; claim it first")
        await conn.execute("UPDATE carts SET store_id = $2 WHERE id = $1", cart_id, store)

    async def changed(self, conn, cart_id: str) -> None:
        await conn.execute("UPDATE carts SET version = version + 1 WHERE id = $1", cart_id)

    async def claim(self, cart_id: str, page_id: str) -> CartClaim:
        """The browser's cart for a page's store.

        A cart already in that store is returned. An unbound legacy cart is bound
        to the store, or, when it holds items from several stores, split: each
        other store's lines move to a new cart of their own, returned in ``carts``
        so the browser can keep one cart per store. A cart of another store is left
        alone and an empty cart is made for this one.
        """
        page, store = await _page_store(page_id)
        found: dict[str, str] = {}
        async with carts._locked(cart_id) as (conn, _currency, cart_store):
            if cart_store and cart_store != store:
                found[cart_store] = cart_id
                target = None
            else:
                target = cart_id
                if not cart_store:
                    await self._split(conn, cart_id, store, found)
                    await conn.execute("UPDATE carts SET store_id = $2, version = version + 1 WHERE id = $1",
                                       cart_id, store)
        if target is None:
            fresh = await carts.create_cart(page)
            found[store] = fresh.id
            return CartClaim(cart=fresh, carts=found)
        found[store] = cart_id
        return CartClaim(cart=await carts.get_cart(cart_id), carts=found)

    @staticmethod
    async def _split(conn, cart_id: str, store: str, found: dict[str, str]) -> None:
        """Move every other store's lines to a new cart of that store."""
        rows = await conn.fetch(
            """SELECT DISTINCT i.store_id FROM cart_items ci JOIN indexes i ON i.id = ci.index_id
                WHERE ci.cart_id = $1 AND i.store_id <> $2""", cart_id, store)
        for r in rows:
            new_id = await conn.fetchval("INSERT INTO carts (store_id) VALUES ($1) RETURNING id", r["store_id"])
            await conn.execute(
                """UPDATE cart_items SET cart_id = $2 WHERE cart_id = $1
                     AND index_id IN (SELECT id FROM indexes WHERE store_id = $3)""", cart_id, new_id, r["store_id"])
            await conn.execute(
                "UPDATE carts SET currency = (SELECT currency FROM carts WHERE id = $1) WHERE id = $2", cart_id, new_id)
            found[r["store_id"]] = new_id
