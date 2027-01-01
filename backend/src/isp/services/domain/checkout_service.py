# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Starting checkout for a cart.

1. The cart must belong to the page's store, and the store needs an active
   payment connection.
2. A live attempt for the cart's current version is returned as it is, whatever
   key the browser sends; the same request key returns its own attempt, but
   only for the cart version it was made for. Live attempts of older versions
   are never redirected to, and a new page is made only once each is closed at
   the provider: an unknown one is reconciled first, an open one is expired
   there and its state read back. Already paid, or not confirmed: checkout
   stays blocked (409).
3. Every line is priced again from the index (strictly: the stock policy
   decides what happens when live stock can't be confirmed). Changed prices are
   written to the cart first, so the cart and the order agree.
4. Under the cart's lock, an order (frozen lines, purchased quantities, totals,
   the connection's rules) and an attempt (status creating, with its own
   provider idempotency key) are written. No transaction is held during the
   provider call.
5. The provider makes the payment page. A clear refusal fails the attempt; no
   clear answer leaves it unknown, and it is reconciled with the same key
   (attempt_reconcile.py) before any new attempt may start.
"""
from __future__ import annotations

import hashlib
import json
import logging
import secrets
import uuid
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import asyncpg

from isp.config import settings
from isp.models.checkout import AttemptReply, OrderStatus
from isp.models.money import is_known
from isp.models.payment_connection import PaymentSettings
from isp.services.domain import attempt_state as A
from isp.services.domain import cart_service as carts
from isp.services.domain.cart_service import CartError
from isp.services.domain.order_totals import snapshot_totals
from isp.services.domain.payment_connection_service import active_for_store, by_id
from isp.services.domain.store_scope import ScopeError, page_store
from isp.services.infra.database import get_pool
from isp.services.infra.payments import adapter
from isp.services.infra.payments.base import Connection, DefiniteFailure, OutcomeUnknown, Snapshot, SnapshotLine

log = logging.getLogger(__name__)
# A "creating" attempt older than this lost its process: treat it as unknown.
STALE_CREATING = timedelta(seconds=30)
# How long a payment page stays open (Stripe allows 30 minutes to 24 hours).
SESSION_LIFETIME = timedelta(minutes=60)


class CheckoutError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _order_id() -> str:
    return "ORD-" + secrets.token_hex(5).upper()


def _reply(row) -> AttemptReply:
    status = A.reply_status(row["status"])
    message = row["error"] or ("This checkout has ended. Please start again." if status == "failed" else "")
    return AttemptReply(status=status, attempt_id=row["id"], url=(row["redirect_url"] or "") if status == "open" else "",
                        message=message if status == "failed" else "")


async def _store_of(page_id: str) -> tuple[str, str]:
    try:
        return await page_store(page_id)
    except ScopeError as e:
        raise CheckoutError(e.status, e.detail) from None


async def available(page_id: str) -> bool:
    """Whether the page's store has a payment connection whose keys are in order."""
    try:
        _page, store = await page_store(page_id)
    except ScopeError:
        return False
    pool = await get_pool()
    async with pool.acquire() as conn:
        found = await active_for_store(conn, store)
    return bool(found) and not adapter(found[0]).check_keys(found[1])


async def start(cart_id: str, page_id: str, request_key: str) -> AttemptReply:
    page, store = await _store_of(page_id)
    try:
        cart = await carts.get_cart(cart_id)
    except CartError as e:
        raise CheckoutError(e.status, e.detail) from None
    if cart.store_id != store:
        raise CheckoutError(409, "This cart isn't for this store")
    pool = await get_pool()
    async with pool.acquire() as conn:
        found = await active_for_store(conn, store)
        same = await conn.fetchrow(
            "SELECT * FROM checkout_attempts WHERE cart_id = $1 AND request_key = $2 ORDER BY created_at DESC LIMIT 1",
            cart_id, request_key)
        live = await conn.fetchrow(
            "SELECT * FROM checkout_attempts WHERE cart_id = $1 AND cart_version = $2 AND status = ANY($3::text[])",
            cart_id, cart.version, list(A.LIVE))
    if same is not None and same["cart_version"] == cart.version:
        return await _settle(same)
    if live is not None:
        return await _settle(live)
    await _retire_older(cart_id, cart.version)
    if not found or adapter(found[0]).check_keys(found[1]):
        raise CheckoutError(409, "Checkout isn't set up for this store yet")
    if not cart.items:
        raise CheckoutError(409, "Your cart is empty")
    _provider, connection, rules = found
    await _check_line_stores(cart, store)
    # An item with no currency of its own is priced in the cart's currency (else the store's),
    # decided here, before its price is converted to minor units.
    fallback = (cart.currency or rules.default_currency or "").upper()
    priced = {}
    for line in cart.items:
        try:
            priced[line.line_id] = await carts.price_item(line.page_id, line.index_id, line.doc_id, line.quantity,
                                                          strict=rules.stock_policy == "block",
                                                          default_currency=fallback)
        except CartError as e:
            raise CheckoutError(e.status, f"{line.title or 'An item'}: {e.detail}") from None
    try:
        attempt_id = await _write_snapshot(cart, page, store, connection, rules, priced, request_key)
    except asyncpg.UniqueViolationError:
        # Another request made the attempt for this version first: answer with it.
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM checkout_attempts WHERE cart_id = $1 AND status = ANY($2::text[]) ORDER BY created_at DESC LIMIT 1",
                cart_id, list(A.LIVE))
        if row is None:
            raise CheckoutError(409, "Your cart changed while checking out. Please try again.") from None
        return await _settle(row)
    return await create_session(attempt_id)


async def _retire_older(cart_id: str, version: int) -> None:
    """Live attempts of an older version of this cart froze other lines and amounts,
    so they must be closed at the provider before a new payment page is made.
    Unknown/creating ones are reconciled first. Open ones are expired there and
    their state read back. While one is unresolved, still payable or already
    paid, no second page is made (409; the browser tries again)."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT id, status FROM checkout_attempts WHERE cart_id = $1 AND cart_version <> $2 AND status = ANY($3::text[])",
            cart_id, version, list(A.LIVE))
    for row in rows:
        if row["status"] != A.OPEN:
            reply = await _settle(await _attempt_row(row["id"]))
            if reply.status == "pending":
                raise CheckoutError(409, "Checkout for an earlier version of your cart is still finishing. "
                                         "Please try again in a moment.")
            if reply.status != "open":
                continue                                  # it ended without a payment page
        await _close_older(row["id"])


async def _attempt_row(attempt_id: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM checkout_attempts WHERE id = $1", attempt_id)


async def _close_older(attempt_id: str) -> None:
    """Expire an older attempt's open payment page at the provider, or refuse to go on."""
    blocked = CheckoutError(409, "We couldn't close the earlier payment page for this cart. Please try again in a moment.")
    pool = await get_pool()
    async with pool.acquire() as conn:
        attempt = await conn.fetchrow("SELECT * FROM checkout_attempts WHERE id = $1", attempt_id)
        found = await by_id(conn, attempt["connection_id"])
    if attempt["status"] != A.OPEN:                       # a webhook moved it meanwhile
        if attempt["status"] == A.COMPLETED:
            raise CheckoutError(409, "An earlier checkout for this cart was already paid. Your order will be confirmed shortly.")
        return
    if found is None or not attempt["provider_session_id"]:
        raise blocked
    provider, current, _rules = found
    if attempt["account_ref"] and attempt["account_ref"] != _account_ref(current):
        raise blocked                                     # other keys can't close a page made with the old ones
    try:
        closed = await adapter(provider).close_checkout(attempt["provider_session_id"], current)
    except (OutcomeUnknown, DefiniteFailure) as e:
        log.warning("Couldn't close an older payment page: attempt=%s %s", attempt_id, e)
        raise blocked from None
    if closed == "complete":
        raise CheckoutError(409, "An earlier checkout for this cart was already paid. Your order will be confirmed shortly.")
    await _finish(attempt_id, A.EXPIRED, error="Replaced: the cart changed after this payment page was made")


async def _check_line_stores(cart, store: str) -> None:
    """Every line must still belong to this store: an index moved to another store
    can't be charged through this store's payment account."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        for line in cart.items:
            index_store = await conn.fetchval("SELECT store_id FROM indexes WHERE id = $1", line.index_id)
            try:
                _page, page_store_id = await page_store(line.page_id)
            except ScopeError:
                page_store_id = None
            if index_store != store or page_store_id != store:
                raise CheckoutError(409, f"{line.title or 'An item'}: this item is no longer sold by this store. "
                                         "Remove it from your cart to continue.")


def _account_ref(connection: Connection) -> str:
    """Identifies the payment account and mode an attempt was made with (never the key itself)."""
    return hashlib.sha256(f"{connection.mode}:{connection.secret_key}".encode()).hexdigest()[:24]


async def _write_snapshot(cart, page: str, store: str, connection: Connection, rules: PaymentSettings,
                          priced: dict, request_key: str) -> str:
    """Order + lines + attempt, under the cart's lock. Returns the attempt id.

    The connection's rules (frozen on the order) and account identity (on the
    attempt) are what every retry of this attempt uses."""
    connection_id = connection.id
    async with carts._locked(cart.id) as (conn, currency, _store):
        version = await conn.fetchval("SELECT version FROM carts WHERE id = $1", cart.id)
        if version != cart.version:
            raise CheckoutError(409, "Your cart changed while checking out. Please review it and try again.")
        rows = await conn.fetch("SELECT * FROM cart_items WHERE cart_id = $1 ORDER BY added_at, doc_id", cart.id)
        changed = False
        for r in rows:
            p = priced.get(str(r["line_id"]))
            if p is None:
                raise CheckoutError(409, "Your cart changed while checking out. Please review it and try again.")
            if p.unit_price_cents != r["unit_price_cents"]:
                changed = True
                await conn.execute("UPDATE cart_items SET unit_price_cents = $2 WHERE line_id = $1", r["line_id"], p.unit_price_cents)
        if changed:
            version = await conn.fetchval("UPDATE carts SET version = version + 1, updated_at = now() WHERE id = $1 RETURNING version", cart.id)
        cur = _order_currency(currency, [priced[str(r["line_id"])].currency for r in rows])
        if not is_known(cur):
            raise CheckoutError(409, "This store's prices have no known currency, so checkout can't start. Set a default currency in Payments (console sidebar)")
        items_amount = sum(priced[str(r["line_id"])].unit_price_cents * r["quantity"] for r in rows)
        totals = snapshot_totals(items_amount, rules)
        order_id = _order_id()
        await conn.execute(
            """INSERT INTO orders (id, store_id, connection_id, cart_id, cart_version, page_id, currency,
                                   prices_include_tax, rules, items_amount, shipping, total)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb, $10, $11, $12)""",
            order_id, store, connection_id, cart.id, version, page, cur, totals.prices_include_tax,
            rules.model_dump_json(), totals.items_amount, totals.shipping, totals.total)
        await conn.executemany(
            """INSERT INTO order_lines (order_id, line_id, index_id, doc_id, title, quantity, unit_price)
               VALUES ($1, $2, $3, $4, $5, $6, $7)""",
            [(order_id, r["line_id"], r["index_id"], r["doc_id"], priced[str(r["line_id"])].title or r["title"],
              r["quantity"], priced[str(r["line_id"])].unit_price_cents) for r in rows])
        return await conn.fetchval(
            """INSERT INTO checkout_attempts (order_id, cart_id, cart_version, connection_id, status, request_key,
                                              provider_key, account_ref)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8) RETURNING id""",
            order_id, cart.id, version, connection_id, A.CREATING, request_key, f"isp-{uuid.uuid4()}",
            _account_ref(connection))


def _order_currency(cart_currency: str, line_currencies: list[str]) -> str:
    """The one currency of the order: the cart's, else the first priced line's.

    Lines were priced with the cart's (else the store's) currency as the fallback, so
    a line still without one was converted without knowing its currency: refused,
    never skipped. Every line must be in the order's currency."""
    lines = [(c or "").upper() for c in line_currencies]
    cur = (cart_currency or next((c for c in lines if c), "")).upper()
    if cur and "" in lines:
        raise CheckoutError(409, "An item in your cart has no currency, so its price can't be trusted. "
                                 "Set a default currency for this store in Payments (console sidebar).")
    other = sorted({c for c in lines if c and c != cur})
    if other:
        raise CheckoutError(409, f"Your cart mixes currencies ({', '.join([cur, *other])}). Remove items so one currency is left.")
    return cur


async def _snapshot(conn, attempt) -> Snapshot:
    order = await conn.fetchrow("SELECT * FROM orders WHERE id = $1", attempt["order_id"])
    lines = await conn.fetch("SELECT * FROM order_lines WHERE order_id = $1 ORDER BY title, doc_id", attempt["order_id"])
    base = f"{settings.sitebuilder_url.rstrip('/')}/p/{quote(order['page_id'], safe='')}/checkout"
    q = f"?a={quote(attempt['id'], safe='')}"
    closes = int((attempt["created_at"] + SESSION_LIFETIME).timestamp())   # from the attempt, so every retry sends the same
    return Snapshot(order_id=order["id"], attempt_id=attempt["id"], cart_id=str(order["cart_id"] or ""), expires_at=closes,
                    currency=order["currency"],
                    lines=[SnapshotLine(title=r["title"], quantity=r["quantity"], unit_price=r["unit_price"], tax_code=r["tax_code"])
                           for r in lines],
                    success_url=f"{base}/success{q}", cancel_url=f"{base}/cancel{q}")


async def create_session(attempt_id: str) -> AttemptReply:
    """Ask the provider for the attempt's payment page (first time, or reconciling with the same key)."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        attempt = await conn.fetchrow("SELECT * FROM checkout_attempts WHERE id = $1", attempt_id)
        if attempt is None:
            raise CheckoutError(404, "Checkout not found")
        if attempt["status"] not in (A.CREATING, A.UNKNOWN):
            return _reply(attempt)
        found = await by_id(conn, attempt["connection_id"])
        snapshot = await _snapshot(conn, attempt)
        frozen = await conn.fetchval("SELECT rules FROM orders WHERE id = $1", attempt["order_id"])
    if found is None:
        return await _finish(attempt_id, A.FAILED_LOCAL, error="This store's payment system was removed")
    provider, current, _rules = found
    if attempt["account_ref"] and attempt["account_ref"] != _account_ref(current):
        # The keys or mode changed after this attempt began: a request with the new keys could
        # open a second, separate payment page. Don't send it; leave the attempt for review.
        await _flag_order(attempt["order_id"], "The payment keys changed while this checkout was in progress")
        return await _finish(attempt_id, A.UNKNOWN, error="The store's payment settings changed during checkout")
    rules = PaymentSettings.model_validate(json.loads(frozen) if isinstance(frozen, str) else frozen)
    connection = replace(current, config=rules.to_provider_config())   # same request on every retry, whatever changed since
    try:
        opened = await adapter(provider).create_checkout(snapshot, connection, attempt["provider_key"])
    except DefiniteFailure as e:
        log.warning("Checkout refused by %s: attempt=%s %s", provider, attempt_id, e)
        return await _finish(attempt_id, A.FAILED_LOCAL, error="The payment system refused this checkout. Please try again later.")
    except OutcomeUnknown as e:
        log.warning("Checkout outcome unknown: attempt=%s %s", attempt_id, e)
        return await _finish(attempt_id, A.UNKNOWN)
    return await _finish(attempt_id, A.OPEN, session_id=opened.session_id, url=opened.url, expires_at=opened.expires_at)


async def _flag_order(order_id: str, reason: str) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE orders SET needs_review = true, review_reason = $2, updated_at = now() WHERE id = $1",
                           order_id, reason)


async def _finish(attempt_id: str, status: str, *, error: str = "", session_id: str | None = None,
                  url: str | None = None, expires_at: datetime | None = None) -> AttemptReply:
    pool = await get_pool()
    async with pool.acquire() as conn, conn.transaction():
        row = await conn.fetchrow("SELECT * FROM checkout_attempts WHERE id = $1 FOR UPDATE", attempt_id)
        if row is None or not A.can_move(row["status"], status):
            return _reply(row) if row else AttemptReply(status="failed", attempt_id=attempt_id, message="Checkout not found")
        row = await conn.fetchrow(
            """UPDATE checkout_attempts SET status = $2, error = $3,
                      provider_session_id = COALESCE($4, provider_session_id), redirect_url = COALESCE($5, redirect_url),
                      expires_at = COALESCE($6, expires_at),
                      reconcile_tries = reconcile_tries + $7,
                      updated_at = now() WHERE id = $1 RETURNING *""",
            attempt_id, status, error, session_id, url, expires_at, 1 if status == A.UNKNOWN else 0)
    return _reply(row)


async def _settle(row) -> AttemptReply:
    """An existing attempt's answer; one still unresolved is reconciled first."""
    stale = row["status"] == A.CREATING and datetime.now(timezone.utc) - row["created_at"] > STALE_CREATING
    if row["status"] == A.UNKNOWN or stale:
        return await create_session(row["id"])
    return _reply(row)


async def attempt_reply(attempt_id: str) -> AttemptReply:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM checkout_attempts WHERE id = $1", attempt_id)
    if row is None:
        raise CheckoutError(404, "Checkout not found")
    return await _settle(row)


async def order_status(attempt_id: str) -> OrderStatus:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """SELECT o.id, o.payment_status, o.total, o.provider_total, o.currency FROM checkout_attempts a
                 JOIN orders o ON o.id = a.order_id WHERE a.id = $1""", attempt_id)
    if row is None:
        raise CheckoutError(404, "Order not found")
    total = row["provider_total"] if row["provider_total"] is not None else row["total"]
    return OrderStatus(order_id=row["id"], status=row["payment_status"], total_minor=total, currency=row["currency"])

