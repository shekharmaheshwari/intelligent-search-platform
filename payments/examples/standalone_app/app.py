# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
A tiny application that uses checkout-adapters on its own: no ISP, no database.

It builds a provider config and an order snapshot by hand, opens a hosted
checkout, verifies a signed webhook and reads the common ProviderEvent.

    python app.py            # offline: mocked Stripe API and a locally signed sample webhook
    python app.py --live     # real Stripe test mode; needs STRIPE_TEST_SECRET_KEY (the page is expired afterwards)

Prints one JSON line with what happened.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import hmac
import json
import os
import sys
import time

import httpx

from checkout_adapters import Connection, ProviderConfig, ProviderEvent, SessionOpen, Snapshot, SnapshotLine, StripeAdapter

SAMPLE_WEBHOOK_SECRET = "whsec_example_only"


def connection(secret_key: str, webhook_secret: str) -> Connection:
    """What the application would load from its own storage."""
    config = ProviderConfig(tax_mode="none", shipping_mode="fixed", fixed_shipping=500, shipping_countries=("US",))
    return Connection(id="example", mode="test", config=config, secret_key=secret_key, webhook_secret=webhook_secret)


def order_snapshot(order_id: str) -> Snapshot:
    """The application's own order, frozen for payment (minor units)."""
    return Snapshot(order_id=order_id, attempt_id=f"{order_id}-a1", currency="USD",
                    lines=[SnapshotLine("Example mug", 2, 1250)],
                    success_url="https://example.com/paid", cancel_url="https://example.com/cart",
                    expires_at=int(time.time()) + 45 * 60)


def offline_client() -> httpx.AsyncClient:
    """Stands in for the Stripe API, so the example runs without keys or network."""
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/checkout/sessions":
            return httpx.Response(200, json={"id": "cs_test_example", "url": "https://checkout.stripe.com/c/pay/cs_test_example",
                                             "expires_at": int(time.time()) + 3600})
        return httpx.Response(200, json={"id": "cs_test_example", "status": "expired"})
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def signed_sample_webhook(session_id: str, order_id: str, secret: str) -> tuple[bytes, dict[str, str]]:
    """A checkout.session.completed event signed the way Stripe signs it."""
    body = {"id": "evt_example", "type": "checkout.session.completed", "livemode": False, "data": {"object": {
        "id": session_id, "payment_status": "paid", "payment_intent": "pi_example", "currency": "usd",
        "client_reference_id": order_id, "metadata": {"order_id": order_id, "attempt_id": f"{order_id}-a1"},
        "amount_subtotal": 2500, "amount_total": 3000,
        "total_details": {"amount_tax": 0, "amount_shipping": 500, "amount_discount": 0}}}}
    raw = json.dumps(body).encode()
    stamp = str(int(time.time()))
    sig = hmac.new(secret.encode(), f"{stamp}.".encode() + raw, hashlib.sha256).hexdigest()
    return raw, {"stripe-signature": f"t={stamp},v1={sig}"}


async def run(live: bool) -> dict:
    if live:
        key = os.environ.get("STRIPE_TEST_SECRET_KEY", "")
        if not key.startswith(("sk_test_", "rk_test_")):
            raise SystemExit("Set STRIPE_TEST_SECRET_KEY to a Stripe test-mode key")
        http = httpx.AsyncClient(timeout=20)
    else:
        key, http = "sk_test_offline", offline_client()
    conn = connection(key, SAMPLE_WEBHOOK_SECRET)
    stripe = StripeAdapter(http=http)
    try:
        problems = stripe.check_keys(conn)
        opened: SessionOpen = await stripe.create_checkout(order_snapshot("EX-1"), conn, idempotency_key=f"example-{int(time.time())}")
        raw, headers = signed_sample_webhook(opened.session_id, "EX-1", SAMPLE_WEBHOOK_SECRET)
        event: ProviderEvent = stripe.parse_webhook(raw, headers, conn)
        closed = await stripe.close_checkout(opened.session_id, conn)
    finally:
        await http.aclose()
    return {"mode": "live" if live else "offline", "key_problems": problems, "session": opened.session_id,
            "event_kind": event.kind, "paid_total": event.totals.total if event.totals else None,
            "order_id": event.extra.get("order_id"), "closed": closed,
            "isp_loaded": any(m == "isp" or m.startswith("isp.") for m in sys.modules)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--live", action="store_true", help="use real Stripe test mode")
    print(json.dumps(asyncio.run(run(parser.parse_args().live))))


if __name__ == "__main__":
    main()
