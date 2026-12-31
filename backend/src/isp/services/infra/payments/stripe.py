# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Stripe Checkout (hosted payment page) and its webhooks.

* Sessions are made with an ``Idempotency-Key``; replaying the same snapshot
  with the same key returns the same session, which is how an unknown outcome
  (timeout) is reconciled without a second payable session.
* Webhooks are verified on the raw body (``Stripe-Signature``, HMAC-SHA256,
  5 minute tolerance) and must match the connection's mode (livemode).
* A page replaced by a newer one is expired through the API, and its real
  state read back, before the new one is made (``close_checkout``).
* Promotion codes are off: discounts aren't allowed yet.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from urllib.parse import quote, urlencode
from datetime import datetime, timedelta, timezone

import httpx

from isp.services.domain.order_totals import ProviderTotals
from isp.services.infra.payments.base import (
    Closed, Connection, DefiniteFailure, InvalidEvent, OutcomeUnknown, ProviderEvent, SessionOpen, Snapshot,
)

API = "https://api.stripe.com/v1"
TOLERANCE_S = 300
SESSION_MINUTES = 60


def session_form(s: Snapshot, conn: Connection) -> list[tuple[str, str]]:
    """The form fields for a Checkout Session. Deterministic for a snapshot, so a replay is identical."""
    cfg = conn.settings
    f: list[tuple[str, str]] = [
        ("mode", "payment"), ("success_url", s.success_url), ("cancel_url", s.cancel_url),
        ("client_reference_id", s.order_id), ("metadata[order_id]", s.order_id),
        ("metadata[attempt_id]", s.attempt_id), ("allow_promotion_codes", "false"),
        ("payment_intent_data[metadata][order_id]", s.order_id),
    ]
    if s.cart_id:
        f += [("metadata[cart_id]", s.cart_id), ("payment_intent_data[metadata][cart_id]", s.cart_id)]
    if s.expires_at:
        f.append(("expires_at", str(s.expires_at)))        # without it Stripe keeps the page open 24 hours
    tax_behavior = "exclusive" if cfg.tax_mode == "provider" else "inclusive"
    for i, line in enumerate(s.lines):
        p = f"line_items[{i}]"
        f += [(f"{p}[quantity]", str(line.quantity)),
              (f"{p}[price_data][currency]", s.currency.lower()),
              (f"{p}[price_data][unit_amount]", str(line.unit_price)),
              (f"{p}[price_data][product_data][name]", (line.title or "Item")[:250]),
              (f"{p}[price_data][tax_behavior]", tax_behavior)]
        if line.tax_code and cfg.tax_mode == "provider":
            f.append((f"{p}[price_data][product_data][tax_code]", line.tax_code))
    if cfg.tax_mode == "provider":
        f += [("automatic_tax[enabled]", "true"), ("billing_address_collection", "required")]
    if cfg.shipping_mode != "none":
        f += [(f"shipping_address_collection[allowed_countries][{i}]", c) for i, c in enumerate(cfg.shipping_countries)]
    if cfg.shipping_mode == "fixed":
        f += [("shipping_options[0][shipping_rate_data][type]", "fixed_amount"),
              ("shipping_options[0][shipping_rate_data][fixed_amount][amount]", str(cfg.fixed_shipping)),
              ("shipping_options[0][shipping_rate_data][fixed_amount][currency]", s.currency.lower()),
              ("shipping_options[0][shipping_rate_data][display_name]", "Shipping"),
              ("shipping_options[0][shipping_rate_data][tax_behavior]", tax_behavior)]
    elif cfg.shipping_mode == "provider":
        f += [(f"shipping_options[{i}][shipping_rate]", r) for i, r in enumerate(cfg.shipping_rate_ids)]
    return f


def verify_signature(raw: bytes, header: str, secret: str, now: float | None = None) -> None:
    parts = [p.split("=", 1) for p in (header or "").split(",") if "=" in p]
    stamp = next((v for k, v in parts if k == "t"), "")
    sigs = [v for k, v in parts if k == "v1"]
    if not secret or not stamp.isdigit() or not sigs:
        raise InvalidEvent("Missing or malformed Stripe-Signature")
    if abs((now or time.time()) - int(stamp)) > TOLERANCE_S:
        raise InvalidEvent("Stripe-Signature timestamp is too old")
    expected = hmac.new(secret.encode(), f"{stamp}.".encode() + raw, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected, s) for s in sigs):
        raise InvalidEvent("Stripe-Signature doesn't match")


def _totals(session: dict) -> ProviderTotals:
    d = session.get("total_details") or {}
    subtotal = int(session.get("amount_subtotal") or 0)
    return ProviderTotals(session_id=str(session.get("id", "")), currency=str(session.get("currency", "")),
                          items_amount=subtotal, discount=int(d.get("amount_discount") or 0),
                          tax=int(d.get("amount_tax") or 0), shipping=int(d.get("amount_shipping") or 0),
                          total=int(session.get("amount_total") or 0))


class StripeAdapter:
    name = "stripe"

    def __init__(self, http: httpx.AsyncClient | None = None, timeout: float = 15.0):
        self._http, self._timeout = http, timeout

    def check_keys(self, conn: Connection, *, for_checkout: bool = True) -> list[str]:
        """Key problems. Saving may leave the webhook secret out (its URL is shown only after
        the first save); checkout needs it, since only verified webhooks confirm payments."""
        want = "sk_live_" if conn.mode == "live" else "sk_test_"
        problems = []
        if not conn.secret_key.startswith((want, want.replace("sk_", "rk_"))):
            problems.append(f"The secret key must be a {conn.mode} key ({want}… or {want.replace('sk_', 'rk_')}…)")
        if not conn.webhook_secret:
            if for_checkout:
                problems.append("Add the webhook signing secret")
        elif not conn.webhook_secret.startswith("whsec_"):
            problems.append("The webhook signing secret starts with whsec_")
        return problems

    async def create_checkout(self, snapshot: Snapshot, conn: Connection, idempotency_key: str) -> SessionOpen:
        form = session_form(snapshot, conn)
        expires = datetime.now(timezone.utc) + timedelta(minutes=SESSION_MINUTES)
        headers = {"Authorization": f"Bearer {conn.secret_key}", "Idempotency-Key": idempotency_key,
                   "Content-Type": "application/x-www-form-urlencoded"}
        try:
            client = self._http or httpx.AsyncClient(timeout=self._timeout)
            try:
                res = await client.post(f"{API}/checkout/sessions", content=urlencode(form), headers=headers)
            finally:
                if self._http is None:
                    await client.aclose()
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise OutcomeUnknown(f"No answer from Stripe ({type(exc).__name__})") from None
        if res.status_code >= 500 or res.status_code in (409, 429):
            raise OutcomeUnknown(f"Stripe answered {res.status_code}")
        try:
            body = res.json()
        except ValueError:
            raise OutcomeUnknown("Stripe's answer wasn't JSON") from None
        if res.status_code >= 400:
            err = body.get("error") or {}
            message = err.get("message") or f"Stripe refused the request ({res.status_code})"
            if err.get("type") == "idempotency_error":
                # The key was already used with other parameters: a session may exist. Not a refusal.
                raise OutcomeUnknown(f"Stripe idempotency conflict: {message}")
            raise DefiniteFailure(message)
        if not body.get("id") or not body.get("url"):
            raise OutcomeUnknown("Stripe's answer had no session")
        when = body.get("expires_at")
        return SessionOpen(session_id=body["id"], url=body["url"],
                           expires_at=datetime.fromtimestamp(when, timezone.utc) if when else expires)

    async def close_checkout(self, session_id: str, conn: Connection) -> Closed:
        """Expire the session; when Stripe won't (already complete or expired), read its state."""
        path = f"/checkout/sessions/{quote(session_id, safe='')}"
        status, body = await self._call("POST", f"{path}/expire", conn)
        if status < 400 and body.get("status") == "expired":
            return "expired"
        status, body = await self._call("GET", path, conn)
        if status >= 400:
            raise OutcomeUnknown(f"Stripe couldn't read the payment page ({status})")
        state = body.get("status")
        if state in ("expired", "complete"):
            return state
        raise OutcomeUnknown(f"The payment page is still {state or 'in an unknown state'}")

    async def _call(self, method: str, path: str, conn: Connection) -> tuple[int, dict]:
        """One API call; no answer, 5xx, 429 or a body that isn't JSON is OutcomeUnknown."""
        headers = {"Authorization": f"Bearer {conn.secret_key}"}
        try:
            client = self._http or httpx.AsyncClient(timeout=self._timeout)
            try:
                res = await client.request(method, f"{API}{path}", headers=headers)
            finally:
                if self._http is None:
                    await client.aclose()
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise OutcomeUnknown(f"No answer from Stripe ({type(exc).__name__})") from None
        if res.status_code >= 500 or res.status_code == 429:
            raise OutcomeUnknown(f"Stripe answered {res.status_code}")
        try:
            return res.status_code, res.json()
        except ValueError:
            raise OutcomeUnknown("Stripe's answer wasn't JSON") from None

    def parse_webhook(self, raw_body: bytes, headers: dict[str, str], conn: Connection) -> ProviderEvent:
        verify_signature(raw_body, headers.get("stripe-signature", ""), conn.webhook_secret)
        try:
            event = json.loads(raw_body)
        except ValueError:
            raise InvalidEvent("Not JSON") from None
        if bool(event.get("livemode")) != (conn.mode == "live"):
            raise InvalidEvent("The event's mode doesn't match this connection")
        etype, obj = event.get("type", ""), (event.get("data") or {}).get("object") or {}
        eid = str(event.get("id", ""))
        if etype in ("checkout.session.completed", "checkout.session.async_payment_succeeded",
                     "checkout.session.async_payment_failed", "checkout.session.expired"):
            status = obj.get("payment_status")
            kind = {"checkout.session.expired": "expired",
                    "checkout.session.async_payment_failed": "failed",
                    "checkout.session.async_payment_succeeded": "paid"}.get(etype)
            if kind is None:   # completed: paid now, or a delayed method still to settle
                kind = "paid" if status in ("paid", "no_payment_required") else "authorized"
            meta = obj.get("metadata") or {}
            return ProviderEvent(event_id=eid, kind=kind, session_id=str(obj.get("id", "")),
                                 payment_ref=str(obj.get("payment_intent") or ""),
                                 totals=_totals(obj) if kind in ("paid", "authorized") else None, raw_type=etype,
                                 extra={"order_id": str(obj.get("client_reference_id") or meta.get("order_id") or ""),
                                        "attempt_id": str(meta.get("attempt_id") or ""),
                                        "cart_id": str(meta.get("cart_id") or "")})
        if etype == "charge.refunded":
            full = bool(obj.get("refunded"))
            return ProviderEvent(event_id=eid, kind="refunded" if full else "partially_refunded",
                                 payment_ref=str(obj.get("payment_intent") or ""), raw_type=etype,
                                 extra={"amount_refunded": int(obj.get("amount_refunded") or 0)})
        return ProviderEvent(event_id=eid, kind="ignored", raw_type=etype)
