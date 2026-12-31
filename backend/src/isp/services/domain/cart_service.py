# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Shopping carts for published Site Builder pages.

Prices never come from the browser. Adding an item names the page it was shown
on; the page (or its pipeline source) says which document fields hold the price,
title, image and URL, and the document is read from the index here. An item can
only come from an index the page actually shows.
"""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from isp.models.cart import MAX_LINES, MAX_QUANTITY, Cart, CartClaim, CartLine
from isp.models.money import exponent, rescale, to_minor
from isp.services.domain import index_service
from isp.services.domain.pipeline.mapping import resolve_path
from isp.models.live_stock import LiveStockResult
from isp.services.infra import typesense_client as ts
from isp.services.infra.database import get_pool
from isp.services.domain.store_scope import ScopeError, page_store
from isp.services.infra.live_stock import store as live_store
from isp.services.infra.live_stock.lookup import LiveStockUnavailable, lookup as live_lookup

log = logging.getLogger(__name__)


class CartError(Exception):
    """A request the cart refuses; ``status`` is the HTTP status to answer with."""
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


@dataclass(frozen=True)
class CardFields:
    """Which document fields a page's card reads."""
    price: str = "price"
    title: str = "title"
    image: str = "images"
    url:   str = ""


@dataclass(frozen=True)
class Priced:
    unit_price_cents: int
    currency: str
    title: str
    image: str
    url: str
    # Units the store says are left (live stock), or None when unknown.
    available_qty: int | None = None


def valid_cart_id(cart_id: str) -> bool:
    try:
        return str(uuid.UUID(cart_id)) == cart_id.lower()
    except ValueError:
        return False


# ── Pricing ──────────────────────────────────────────────────────────────────

def to_cents(value: Any) -> int | None:
    """``12.5`` / ``"12.50"`` / ``"$1,299.00"`` → hundredths; None when there is no usable price.
    Live stock prices are read this way, then moved to the cart currency's minor unit."""
    return to_minor(value, "USD")


def _first_text(value: Any) -> str:
    if isinstance(value, list):
        value = next((v for v in value if v), "")
    if isinstance(value, dict):
        value = value.get("src") or value.get("url") or ""
    return str(value or "")


def _lookup(doc: dict, path: str) -> Any:
    """A card field: the document's own field, else the catalogue's metadata JSON (as the page reads it)."""
    if not path:
        return None
    val = resolve_path(doc, path)
    if val in (None, "") and doc.get("metadata"):
        meta = doc["metadata"]
        try:
            meta = json.loads(meta) if isinstance(meta, str) else meta
        except ValueError:
            meta = None
        if isinstance(meta, dict):
            val = resolve_path(meta, path)
    return val


def price_document(doc: dict, fields: CardFields, live: LiveStockResult | None = None,
                   quantity: int = 1, default_currency: str = "", require_stock: bool = False) -> Priced:
    """Price and stock check for ``quantity`` of an item; live values win over the indexed ones.

    ``default_currency`` is the store's currency for items that carry none. It is
    resolved *before* converting to minor units, so 100 with a JPY default is ¥100.
    ``require_stock`` (checkout, stock policy "block"): only an explicit answer
    counts — live availability/quantity, or an in_stock/available field — never
    a missing field read as "available".
    """
    currency = ((live.currency if live else "") or str(doc.get("currency") or "") or default_currency).upper()[:3]
    if live and live.price_cents is not None:
        cents = rescale(live.price_cents, 2, exponent(currency))
    else:
        cents = to_minor(_lookup(doc, fields.price), currency)
    if cents is None:
        raise CartError(422, "This item has no price, so it can't be added to the cart")
    if require_stock and not _stock_confirmed(doc, live):
        raise CartError(409, "We can't confirm this item is in stock, so it can't be bought right now")
    available = live.available if live and live.available is not None else doc.get("in_stock", doc.get("available", True))
    if available is False or (live and live.quantity == 0):
        raise CartError(409, "This item is out of stock")
    if live and live.quantity is not None and quantity > live.quantity:
        raise CartError(409, f"Only {live.quantity} available")
    return Priced(
        unit_price_cents=cents,
        currency=currency,
        title=_first_text(_lookup(doc, fields.title) or doc.get("title")),
        image=_first_text(_lookup(doc, fields.image) or doc.get("image")),
        url=_first_text(_lookup(doc, fields.url)) if fields.url else _first_text(doc.get("url")),
        available_qty=live.quantity if live else None,
    )


def _stock_confirmed(doc: dict, live: LiveStockResult | None) -> bool:
    """Whether stock is known explicitly (live answer, or a stock field in the index)."""
    if live is not None and (live.available is not None or live.quantity is not None):
        return True
    return "in_stock" in doc or "available" in doc


async def _page_card_fields(page_id: str, index_id: str) -> CardFields:
    """The card fields ``page_id`` uses for ``index_id``; refuses an index the page doesn't show."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT index_id, pipeline_id, config FROM site_pages WHERE id = $1 OR slug = $1", page_id)
    if not row:
        raise CartError(404, "Page not found")
    config = row["config"]
    config = json.loads(config) if isinstance(config, str) else (config or {})
    if row["index_id"]:
        if row["index_id"] != index_id:
            raise CartError(422, "This item isn't from this page's index")
        card = config.get("card") or {}
        return CardFields(price=card.get("price_field") or "price", title=card.get("title_field") or "title",
                          image=card.get("image_field") or "images", url=card.get("url_field") or "")
    if row["pipeline_id"]:
        from isp.services.infra.pipeline.wiring import get_pipeline_service
        pipeline = await get_pipeline_service().get(row["pipeline_id"])
        src = next((s for s in pipeline.enabled_sources() if s.index_id == index_id), None)
        if src is None:
            raise CartError(422, "This item isn't from this page's pipeline")
        m = src.card_mapping or {}
        return CardFields(price=m.get("price") or "price", title=m.get("title") or "title",
                          image=m.get("image") or "image", url=m.get("url") or "url")
    raise CartError(422, "This page has no products")


async def fetch_document(index_id: str, doc_id: str):
    """(index meta, document) — the document read from the index, in the index's scope."""
    meta = await index_service.get_index(index_id)
    if meta is None:
        raise CartError(404, "Index not found")
    if meta.is_external:
        docs = await asyncio.to_thread(ts.fetch_documents_in_scope, meta.external_collection, [doc_id],
                                       meta.external_filter, meta.external_query_by)
        doc = docs[0] if docs else None
    else:
        doc = await asyncio.to_thread(ts.retrieve_document, ts.collection_name(meta.id), doc_id)
    if not doc:
        raise CartError(404, "Item not found")
    return meta, doc


async def _live(meta, doc_id: str, doc: dict, strict: bool = False) -> LiveStockResult | None:
    """The store's real stock and price (``routers/live_stock.py``), or None to use the index.

    ``strict`` (checkout with stock policy "block"): when live stock is set up
    but can't be reached, refuse instead of falling back to the index.
    """
    cfg = await live_store.get_config(meta.id)
    try:
        return await live_lookup(meta.id, doc_id, doc, cfg, meta.connectors, to_cents, use_cache=not strict)
    except LiveStockUnavailable as exc:
        log.warning("Live stock lookup failed: index=%s error=%s", meta.id, exc)
        if strict or cfg.on_error == "refuse":
            raise CartError(503, "We can't confirm stock right now. Please try again.") from None
        return None


async def price_item(page_id: str, index_id: str, doc_id: str, quantity: int = 1, strict: bool = False,
                     default_currency: str = "") -> Priced:
    fields = await _page_card_fields(page_id, index_id)
    meta, doc = await fetch_document(index_id, doc_id)
    return price_document(doc, fields, await _live(meta, doc_id, doc, strict), quantity,
                          default_currency=default_currency, require_stock=strict)


# ── Storage ──────────────────────────────────────────────────────────────────

async def _store_of(page_id: str) -> tuple[str, str]:
    try:
        return await page_store(page_id)
    except ScopeError as e:
        raise CartError(e.status, e.detail) from None


async def create_cart(page_id: str | None = None) -> Cart:
    """A new empty cart, bound to the page's store when a page is given."""
    store = (await _store_of(page_id))[1] if page_id else None
    pool = await get_pool()
    async with pool.acquire() as conn:
        cart_id = await conn.fetchval("INSERT INTO carts (store_id) VALUES ($1) RETURNING id", store)
    return Cart(id=cart_id, store_id=store or "")


def _line(r) -> CartLine:
    return CartLine(line_id=str(r["line_id"]), index_id=r["index_id"], doc_id=r["doc_id"], page_id=r["page_id"],
                    quantity=r["quantity"], unit_price_cents=r["unit_price_cents"],
                    line_total_cents=r["unit_price_cents"] * r["quantity"], title=r["title"], image=r["image"], url=r["url"])


async def get_cart(cart_id: str, conn=None) -> Cart:
    if not valid_cart_id(cart_id):
        raise CartError(404, "Cart not found")
    if conn is None:
        pool = await get_pool()
        async with pool.acquire() as c:
            return await get_cart(cart_id, c)
    cart = await conn.fetchrow("SELECT id, currency, store_id, version FROM carts WHERE id = $1", cart_id)
    if not cart:
        raise CartError(404, "Cart not found")
    rows = await conn.fetch("SELECT * FROM cart_items WHERE cart_id = $1 ORDER BY added_at, doc_id", cart_id)
    lines = [_line(r) for r in rows]
    return Cart(id=cart["id"], store_id=cart["store_id"] or "", version=cart["version"], currency=cart["currency"],
                currency_exponent=exponent(cart["currency"]), items=lines,
                item_count=sum(line.quantity for line in lines),
                subtotal_cents=sum(line.line_total_cents for line in lines))


@asynccontextmanager
async def _locked(cart_id: str):
    """A transaction holding the cart's row lock; yields (connection, currency, store id).

    Every change re-reads the cart inside this lock, so two requests for the
    same cart run one after the other instead of overwriting each other.
    """
    if not valid_cart_id(cart_id):
        raise CartError(404, "Cart not found")
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow("SELECT currency, store_id FROM carts WHERE id = $1 FOR UPDATE", cart_id)
            if row is None:
                raise CartError(404, "Cart not found")
            yield conn, row["currency"], row["store_id"]


async def _bind_store(conn, cart_id: str, cart_store: str | None, store: str) -> None:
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


def _check_currency(cart_currency: str, priced: Priced, only_line: bool) -> None:
    # A cart whose only line is the one being changed may take that line's new currency.
    if cart_currency and priced.currency and cart_currency != priced.currency and not only_line:
        raise CartError(409, f"This cart is in {cart_currency}; this item is priced in {priced.currency}")


async def add_item(cart_id: str, page_id: str, index_id: str, doc_id: str, quantity: int) -> Cart:
    """Add ``quantity`` of an item (adding to an existing line), re-pricing it from the index."""
    await get_cart(cart_id)                                   # 404 before any pricing work
    _page, store = await _store_of(page_id)
    priced = await price_item(page_id, index_id, doc_id, quantity)
    async with _locked(cart_id) as (conn, currency, cart_store):
        await _bind_store(conn, cart_id, cart_store, store)
        have = await conn.fetchval(
            "SELECT quantity FROM cart_items WHERE cart_id = $1 AND index_id = $2 AND doc_id = $3",
            cart_id, index_id, doc_id) or 0
        lines = await conn.fetchval("SELECT count(*) FROM cart_items WHERE cart_id = $1", cart_id)
        if not have and lines >= MAX_LINES:
            raise CartError(409, f"A cart holds at most {MAX_LINES} different items")
        new_qty = min(have + quantity, MAX_QUANTITY)
        if priced.available_qty is not None and new_qty > priced.available_qty:
            msg = f"Only {priced.available_qty} available"
            raise CartError(409, msg + (f", and you already have {have} in your cart" if have else ""))
        _check_currency(currency, priced, only_line=bool(have) and lines == 1)
        await _write_line(conn, cart_id, page_id, index_id, doc_id, new_qty, priced)
    return await get_cart(cart_id)


async def set_quantity(cart_id: str, index_id: str, doc_id: str, quantity: int) -> Cart:
    """Set a line's quantity (0 removes it), re-pricing it from the index."""
    cart = await get_cart(cart_id)
    line = next((i for i in cart.items if i.index_id == index_id and i.doc_id == doc_id), None)
    if line is None:
        raise CartError(404, "That item isn't in the cart")
    if quantity == 0:
        return await remove_item(cart_id, index_id, doc_id)
    priced = await price_item(line.page_id, index_id, doc_id, quantity)
    async with _locked(cart_id) as (conn, currency, _store):
        still_there = await conn.fetchval(
            "SELECT 1 FROM cart_items WHERE cart_id = $1 AND index_id = $2 AND doc_id = $3",
            cart_id, index_id, doc_id)
        if not still_there:
            raise CartError(404, "That item isn't in the cart")
        lines = await conn.fetchval("SELECT count(*) FROM cart_items WHERE cart_id = $1", cart_id)
        _check_currency(currency, priced, only_line=lines == 1)
        await _write_line(conn, cart_id, line.page_id, index_id, doc_id, quantity, priced)
    return await get_cart(cart_id)


async def remove_item(cart_id: str, index_id: str, doc_id: str) -> Cart:
    async with _locked(cart_id) as (conn, _currency, _store):
        await conn.execute("DELETE FROM cart_items WHERE cart_id = $1 AND index_id = $2 AND doc_id = $3",
                           cart_id, index_id, doc_id)
        # An empty cart takes the currency of whatever is added next.
        await conn.execute(
            "UPDATE carts SET updated_at = now(), version = version + 1, currency = CASE WHEN EXISTS "
            "(SELECT 1 FROM cart_items WHERE cart_id = $1) THEN currency ELSE '' END WHERE id = $1", cart_id)
    return await get_cart(cart_id)


async def _write_line(conn, cart_id: str, page_id: str, index_id: str, doc_id: str, quantity: int,
                      p: Priced) -> None:
    """Upsert a line and set the cart's currency. Runs inside ``_locked``."""
    await conn.execute(
        """INSERT INTO cart_items (cart_id, page_id, index_id, doc_id, quantity, unit_price_cents, title, image, url)
           VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
           ON CONFLICT (cart_id, index_id, doc_id) DO UPDATE SET
             quantity = EXCLUDED.quantity, unit_price_cents = EXCLUDED.unit_price_cents,
             title = EXCLUDED.title, image = EXCLUDED.image, url = EXCLUDED.url""",
        cart_id, page_id, index_id, doc_id, quantity, p.unit_price_cents, p.title, p.image, p.url)
    lines = await conn.fetchval("SELECT count(*) FROM cart_items WHERE cart_id = $1", cart_id)
    # The cart takes the line's currency when empty before, or when this is its only line.
    await conn.execute(
        "UPDATE carts SET updated_at = now(), version = version + 1, "
        "currency = CASE WHEN currency = '' OR $3 = 1 THEN $2 ELSE currency END WHERE id = $1",
        cart_id, p.currency, lines)


async def claim_cart(cart_id: str, page_id: str) -> CartClaim:
    """The browser's cart for a page's store.

    A cart already in that store is returned. An unbound legacy cart is bound
    to the store, or, when it holds items from several stores, split: each
    other store's lines move to a new cart of their own, returned in ``carts``
    so the browser can keep one cart per store. A cart of another store is left
    alone and an empty cart is made for this one.
    """
    page, store = await _store_of(page_id)
    carts: dict[str, str] = {}
    async with _locked(cart_id) as (conn, _currency, cart_store):
        if cart_store and cart_store != store:
            carts[cart_store] = cart_id
            target = None
        else:
            target = cart_id
            if not cart_store:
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
                    carts[r["store_id"]] = new_id
                await conn.execute("UPDATE carts SET store_id = $2, version = version + 1 WHERE id = $1", cart_id, store)
    if target is None:
        fresh = await create_cart(page)
        carts[store] = fresh.id
        return CartClaim(cart=fresh, carts=carts)
    carts[store] = cart_id
    return CartClaim(cart=await get_cart(cart_id), carts=carts)
