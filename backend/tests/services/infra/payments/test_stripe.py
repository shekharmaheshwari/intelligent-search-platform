# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Stripe adapter: deterministic sessions, outcome classes, signed webhooks."""
from __future__ import annotations

import hashlib
import hmac
import json
import time

import httpx
import pytest

from isp.models.payment_connection import PaymentSettings
from isp.services.infra.payments.base import Connection, DefiniteFailure, InvalidEvent, OutcomeUnknown, Snapshot, SnapshotLine
from isp.services.infra.payments.stripe import StripeAdapter, session_form, verify_signature

SET = PaymentSettings(tax_mode="provider", shipping_mode="fixed", fixed_shipping=500, shipping_countries=["US", "CA"])
CONN = Connection(id="c1", mode="test", settings=SET, secret_key="sk_test_x", webhook_secret="whsec_abc")
SNAP = Snapshot(order_id="ORD-1", attempt_id="a1", currency="USD", lines=[SnapshotLine("Shoe", 2, 4999)],
                success_url="https://s/ok?a=a1", cancel_url="https://s/no?a=a1")


def _adapter(handler) -> StripeAdapter:
    return StripeAdapter(http=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def test_session_form_is_deterministic_and_has_no_promo_codes():
    f = dict(session_form(SNAP, CONN))
    assert session_form(SNAP, CONN) == session_form(SNAP, CONN)
    assert f["allow_promotion_codes"] == "false" and f["automatic_tax[enabled]"] == "true"
    assert f["line_items[0][price_data][unit_amount]"] == "4999" and f["line_items[0][price_data][currency]"] == "usd"
    assert f["line_items[0][price_data][tax_behavior]"] == "exclusive"
    assert f["shipping_options[0][shipping_rate_data][fixed_amount][amount]"] == "500"
    assert f["shipping_address_collection[allowed_countries][1]"] == "CA"


async def test_session_is_made_with_the_idempotency_key():
    seen = {}
    def handler(req: httpx.Request):
        seen["key"] = req.headers["Idempotency-Key"]
        return httpx.Response(200, json={"id": "cs_1", "url": "https://checkout.stripe.com/c/cs_1", "expires_at": 2_000_000_000})
    opened = await _adapter(handler).create_checkout(SNAP, CONN, "isp-k1")
    assert (opened.session_id, seen["key"]) == ("cs_1", "isp-k1")


@pytest.mark.parametrize("handler, error", [
    (lambda r: httpx.Response(400, json={"error": {"message": "Invalid currency"}}), DefiniteFailure),
    (lambda r: httpx.Response(500, json={}), OutcomeUnknown),
    (lambda r: httpx.Response(429, json={}), OutcomeUnknown),
    (lambda r: httpx.Response(400, json={"error": {"type": "idempotency_error", "message": "Keys for idempotent requests can only be used with the same parameters"}}), OutcomeUnknown),
    (lambda r: (_ for _ in ()).throw(httpx.ReadTimeout("slow")), OutcomeUnknown),
])
async def test_outcomes_are_classified(handler, error):
    with pytest.raises(error):
        await _adapter(handler).create_checkout(SNAP, CONN, "k")


def _signed(body: dict, secret="whsec_abc", at=None) -> tuple[bytes, dict]:
    raw = json.dumps(body).encode()
    t = str(int(at or time.time()))
    sig = hmac.new(secret.encode(), f"{t}.".encode() + raw, hashlib.sha256).hexdigest()
    return raw, {"stripe-signature": f"t={t},v1={sig}"}


def _completed(status="paid", livemode=False):
    return {"id": "evt_1", "type": "checkout.session.completed", "livemode": livemode, "data": {"object": {
        "id": "cs_1", "payment_status": status, "payment_intent": "pi_1", "currency": "usd", "client_reference_id": "ORD-1",
        "metadata": {"order_id": "ORD-1", "attempt_id": "a1", "cart_id": "cart-1"}, "amount_subtotal": 9998, "amount_total": 11298,
        "total_details": {"amount_tax": 800, "amount_shipping": 500, "amount_discount": 0}}}}


def test_paid_webhook_is_read():
    raw, headers = _signed(_completed())
    e = StripeAdapter().parse_webhook(raw, headers, CONN)
    assert (e.kind, e.session_id, e.payment_ref, e.extra["attempt_id"]) == ("paid", "cs_1", "pi_1", "a1")
    assert e.extra["cart_id"] == "cart-1"                          # the cart id comes back from Stripe
    assert (e.totals.items_amount, e.totals.tax, e.totals.shipping, e.totals.total) == (9998, 800, 500, 11298)


def test_delayed_payment_is_authorized_not_paid():
    raw, headers = _signed(_completed(status="unpaid"))
    assert StripeAdapter().parse_webhook(raw, headers, CONN).kind == "authorized"


@pytest.mark.parametrize("make", [
    lambda: (_signed(_completed())[0], {"stripe-signature": "t=1,v1=bad"}),
    lambda: _signed(_completed(), secret="whsec_other"),
    lambda: _signed(_completed(), at=time.time() - 3600),
    lambda: _signed(_completed(livemode=True)),            # live event, test connection
])
def test_bad_webhooks_are_rejected(make):
    raw, headers = make()
    with pytest.raises(InvalidEvent):
        StripeAdapter().parse_webhook(raw, headers, CONN)


def test_signature_check_uses_the_raw_body():
    raw, headers = _signed({"a": 1})
    verify_signature(raw, headers["stripe-signature"], "whsec_abc")
    with pytest.raises(InvalidEvent):
        verify_signature(raw + b" ", headers["stripe-signature"], "whsec_abc")


def test_key_checks_follow_the_mode():
    assert StripeAdapter().check_keys(CONN) == []
    live = Connection(id="c", mode="live", settings=SET, secret_key="sk_test_x", webhook_secret="nope")
    assert len(StripeAdapter().check_keys(live)) == 2


def test_webhook_secret_can_wait_until_after_the_first_save():
    no_hook = Connection(id="c", mode="test", settings=SET, secret_key="sk_test_x", webhook_secret="")
    assert StripeAdapter().check_keys(no_hook, for_checkout=False) == []
    assert StripeAdapter().check_keys(no_hook) == ["Add the webhook signing secret"]   # checkout stays off


def test_cart_id_is_sent_with_the_session_and_payment():
    from dataclasses import replace
    f = dict(session_form(replace(SNAP, cart_id="cart-1"), CONN))
    assert f["metadata[cart_id]"] == "cart-1"
    assert f["payment_intent_data[metadata][cart_id]"] == "cart-1"
    assert "metadata[cart_id]" not in dict(session_form(SNAP, CONN))


def test_payment_page_expiry_is_sent_when_set():
    from dataclasses import replace
    assert dict(session_form(replace(SNAP, expires_at=1900000000), CONN))["expires_at"] == "1900000000"
    assert "expires_at" not in dict(session_form(SNAP, CONN))


def _closing(expire, read=None, calls=None):
    def handler(req: httpx.Request):
        if calls is not None:
            calls.append((req.method, req.url.path))
        if req.url.path.endswith("/expire"):
            return expire(req)
        return read(req)
    return _adapter(handler)


async def test_close_expires_the_session():
    calls = []
    a = _closing(lambda r: httpx.Response(200, json={"id": "cs_1", "status": "expired"}), calls=calls)
    assert await a.close_checkout("cs_1", CONN) == "expired"
    assert calls == [("POST", "/v1/checkout/sessions/cs_1/expire")]


@pytest.mark.parametrize("state", ["complete", "expired"])
async def test_close_reads_the_state_when_stripe_wont_expire(state):
    refused = lambda r: httpx.Response(400, json={"error": {"message": "Only open sessions can be expired"}})
    a = _closing(refused, lambda r: httpx.Response(200, json={"id": "cs_1", "status": state}))
    assert await a.close_checkout("cs_1", CONN) == state


@pytest.mark.parametrize("expire, read", [
    (lambda r: httpx.Response(500, json={}), None),
    (lambda r: (_ for _ in ()).throw(httpx.ReadTimeout("slow")), None),
    (lambda r: httpx.Response(400, json={}), lambda r: httpx.Response(200, json={"status": "open"})),
    (lambda r: httpx.Response(400, json={}), lambda r: httpx.Response(404, json={})),
])
async def test_close_is_unknown_unless_confirmed(expire, read):
    with pytest.raises(OutcomeUnknown):
        await _closing(expire, read).close_checkout("cs_1", CONN)
