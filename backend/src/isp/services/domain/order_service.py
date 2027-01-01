# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Provider webhooks → orders.

* The webhook URL names the connection; its secret verifies the raw body and
  its mode must match the event's (adapter.parse_webhook).
* Each provider event is recorded once (payment_events primary key); a
  duplicate changes nothing.
* The order is found by the attempt's session id, or (an attempt whose
  outcome was unknown) by the order/attempt ids the provider echoes back,
  which then also fills in the session id.
* A verified payment is always recorded, even after ISP gave up on the
  attempt (marked late). Totals are checked against the order's frozen rules;
  a mismatch marks it for review instead of dropping it.
* The first paid event removes the purchased lines from the cart, in the same
  transaction (cart_cleanup.py).
"""
from __future__ import annotations

import json
import logging

from isp.models.checkout import Order, OrderLine
from isp.models.payment_connection import PaymentSettings
from isp.services.domain import attempt_state as A
from isp.services.domain import payment_state as P
from isp.services.domain.cart_cleanup import remove_purchased
from isp.services.domain.order_totals import ProviderTotals, Totals, verify
from isp.services.domain.payment_connection_service import by_id
from isp.services.infra.database import get_pool
from isp.services.infra.payments import adapter
from isp.services.infra.payments.base import InvalidEvent, ProviderEvent

log = logging.getLogger(__name__)


class WebhookError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


async def handle_webhook(connection_id: str, raw: bytes, headers: dict[str, str]) -> str:
    """Verify and apply one webhook. Returns what happened (for the log and the provider's dashboard)."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        found = await by_id(conn, connection_id)
    if found is None:
        raise WebhookError(404, "Unknown payment connection")
    provider, connection, _rules = found
    try:
        event = adapter(provider).parse_webhook(raw, {k.lower(): v for k, v in headers.items()}, connection)
    except InvalidEvent as e:
        log.warning("Rejected webhook: connection=%s %s", connection_id, e)
        raise WebhookError(400, str(e)) from None
    if event.kind == "ignored" or not event.event_id:
        return "ignored"
    async with pool.acquire() as conn, conn.transaction():
        fresh = await conn.fetchval(
            """INSERT INTO payment_events (connection_id, event_id, kind, payload)
               VALUES ($1, $2, $3, $4::jsonb) ON CONFLICT DO NOTHING RETURNING event_id""",
            connection_id, event.event_id, event.kind, json.dumps(_payload(event)))
        if fresh is None:
            return "duplicate"
        attempt = await _find_attempt(conn, connection_id, event)
        order_id = attempt["order_id"] if attempt else await conn.fetchval(
            "SELECT id FROM orders WHERE connection_id = $1 AND provider_payment_id = $2", connection_id, event.payment_ref or None)
        if order_id is None:
            # Providers don't promise order (a refund can arrive before the payment). Keep it
            # and apply it once the order is known, instead of losing it as a "duplicate".
            log.warning("Webhook for no known order yet, kept: connection=%s event=%s", connection_id, event.event_id)
            await conn.execute("UPDATE payment_events SET applied = false WHERE connection_id = $1 AND event_id = $2",
                               connection_id, event.event_id)
            return "pending"
        await conn.execute("UPDATE payment_events SET order_id = $3 WHERE connection_id = $1 AND event_id = $2",
                           connection_id, event.event_id, order_id)
        result = await _apply(conn, order_id, attempt, event)
        await _apply_pending(conn, connection_id, order_id, event)
        return result


def _payload(event: ProviderEvent) -> dict:
    """Enough of the event to apply it later (no customer details)."""
    t = event.totals
    return {"type": event.raw_type, "kind": event.kind, "session": event.session_id, "payment": event.payment_ref,
            "extra": event.extra,
            "totals": None if t is None else {k: getattr(t, k) for k in
                                              ("session_id", "currency", "items_amount", "discount", "tax", "shipping", "total")}}


def _event_from(event_id: str, payload: dict) -> ProviderEvent:
    t = payload.get("totals")
    return ProviderEvent(event_id=event_id, kind=payload.get("kind", ""), session_id=payload.get("session", ""),
                         payment_ref=payload.get("payment", ""), raw_type=payload.get("type", ""),
                         extra=payload.get("extra") or {}, totals=ProviderTotals(**t) if t else None)


async def _apply_pending(conn, connection_id: str, order_id: str, event: ProviderEvent) -> None:
    """Apply kept events that belong to this order now that it is known (oldest first)."""
    refs = [r for r in (event.payment_ref, event.session_id) if r]
    if not refs:
        return
    rows = await conn.fetch(
        """SELECT event_id, payload FROM payment_events
            WHERE connection_id = $1 AND NOT applied
              AND (payload->>'payment' = ANY($2::text[]) OR payload->>'session' = ANY($2::text[]))
            ORDER BY received_at FOR UPDATE""", connection_id, refs)
    for r in rows:
        payload = r["payload"] if isinstance(r["payload"], dict) else json.loads(r["payload"])
        await _apply(conn, order_id, None, _event_from(r["event_id"], payload))
        await conn.execute("UPDATE payment_events SET applied = true, order_id = $3 WHERE connection_id = $1 AND event_id = $2",
                           connection_id, r["event_id"], order_id)


async def _find_attempt(conn, connection_id: str, event: ProviderEvent):
    if event.session_id:
        row = await conn.fetchrow(
            "SELECT * FROM checkout_attempts WHERE connection_id = $1 AND provider_session_id = $2 FOR UPDATE",
            connection_id, event.session_id)
        if row:
            return row
    ids = event.extra
    if ids.get("attempt_id") and ids.get("order_id"):
        row = await conn.fetchrow(
            """SELECT * FROM checkout_attempts WHERE id::text = $1 AND order_id = $2 AND connection_id = $3
                 AND (provider_session_id IS NULL OR provider_session_id = $4) FOR UPDATE""",
            ids["attempt_id"], ids["order_id"], connection_id, event.session_id)
        if row and event.session_id and not row["provider_session_id"]:
            await conn.execute("UPDATE checkout_attempts SET provider_session_id = $2 WHERE id = $1", row["id"], event.session_id)
            row = await conn.fetchrow("SELECT * FROM checkout_attempts WHERE id = $1", row["id"])
        return row
    return None


async def _apply(conn, order_id: str, attempt, event: ProviderEvent) -> str:
    order = await conn.fetchrow("SELECT * FROM orders WHERE id = $1 FOR UPDATE", order_id)
    if event.kind == "expired":
        if attempt and A.can_move(attempt["status"], A.EXPIRED):
            await _attempt(conn, attempt["id"], A.EXPIRED)
        return "expired"
    if event.kind not in P.EVENT_KINDS:
        return "ignored"
    current = order["payment_status"]
    new = P.next_status(current, event.kind)
    updates: dict = {"payment_status": new}
    if event.payment_ref:
        updates["provider_payment_id"] = event.payment_ref
    if event.totals is not None and event.kind in (P.PAID, P.AUTHORIZED):
        rules = PaymentSettings.model_validate(json.loads(order["rules"]) if isinstance(order["rules"], str) else order["rules"])
        snap = Totals(items_amount=order["items_amount"], prices_include_tax=order["prices_include_tax"],
                      shipping=order["shipping"])
        final, reason = verify(snap, order["currency"], attempt["provider_session_id"] if attempt else "", event.totals, rules)
        updates.update(tax_added=final.tax_added, tax_included=final.tax_included, shipping=final.shipping,
                       discount=event.totals.discount, total=final.total, provider_total=event.totals.total)
        if reason:
            updates.update(needs_review=True, review_reason=reason)
    echoed = str(event.extra.get("cart_id") or "")
    cart_mismatch = bool(echoed) and echoed != str(order["cart_id"] or "")
    if cart_mismatch:
        updates.update(needs_review=True, review_reason=f"The payment names cart {echoed}, not this order's cart")
    if new == P.PAID and current != P.PAID:
        if attempt is not None and attempt["status"] not in (A.OPEN, A.COMPLETED):
            updates["late_payment"] = True
        if attempt is not None and A.can_move(attempt["status"], A.COMPLETED):
            await _attempt(conn, attempt["id"], A.COMPLETED)
    sets = ", ".join(f"{k} = ${i + 2}" for i, k in enumerate(updates))
    await conn.execute(f"UPDATE orders SET {sets}, updated_at = now() WHERE id = $1", order_id, *updates.values())
    if new == P.PAID and not cart_mismatch:          # never touch a cart the payment doesn't name
        await remove_purchased(conn, order_id, order["cart_id"])
    return new


async def _attempt(conn, attempt_id: str, status: str) -> None:
    await conn.execute("UPDATE checkout_attempts SET status = $2, updated_at = now() WHERE id = $1", attempt_id, status)


# ── Admin reads ──────────────────────────────────────────────────────────────

def _order(r, lines=()) -> Order:
    return Order(id=r["id"], store_id=r["store_id"], connection_id=r["connection_id"], page_id=r["page_id"],
                 cart_id=str(r.get("cart_id") or ""), provider_payment_id=r.get("provider_payment_id") or "",
                 provider_mode=r.get("provider_mode") or "",
                 currency=r["currency"], prices_include_tax=r["prices_include_tax"], items_amount=r["items_amount"],
                 discount=r["discount"], tax_included=r["tax_included"], tax_added=r["tax_added"], shipping=r["shipping"],
                 total=r["total"], provider_total=r["provider_total"], payment_status=r["payment_status"],
                 attempt_status=r.get("attempt_status") or "", needs_review=r["needs_review"],
                 review_reason=r["review_reason"], late_payment=r["late_payment"], created_at=r["created_at"].isoformat(),
                 item_count=r.get("item_count") if r.get("item_count") is not None else sum(x["quantity"] for x in lines),
                 lines=[OrderLine(line_id=str(x["line_id"]), index_id=x["index_id"], doc_id=x["doc_id"], title=x["title"],
                                  quantity=x["quantity"], unit_price=x["unit_price"]) for x in lines])


_SELECT = """SELECT o.*, a.status AS attempt_status, c.mode AS provider_mode,
                    (SELECT COALESCE(sum(l.quantity), 0) FROM order_lines l WHERE l.order_id = o.id)::int AS item_count
               FROM orders o
               LEFT JOIN checkout_attempts a ON a.order_id = o.id
               LEFT JOIN payment_connections c ON c.id = o.connection_id"""


async def list_orders(store_id: str | None, limit: int = 100) -> list[Order]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(f"{_SELECT} WHERE ($1::text IS NULL OR o.store_id = $1) ORDER BY o.created_at DESC LIMIT $2",
                                store_id, limit)
    return [_order(dict(r)) for r in rows]


async def get_order(order_id: str) -> Order | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(f"{_SELECT} WHERE o.id = $1", order_id)
        lines = await conn.fetch("SELECT * FROM order_lines WHERE order_id = $1 ORDER BY title", order_id) if row else []
    return _order(dict(row), lines) if row else None
