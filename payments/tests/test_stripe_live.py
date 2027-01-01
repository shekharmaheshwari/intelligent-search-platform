# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Real Stripe test mode. Runs only with `-m live` and STRIPE_TEST_SECRET_KEY set to a test key;
every page it opens is expired before the test ends."""
from __future__ import annotations

import os
import time
import uuid

import pytest

from checkout_adapters import Connection, ProviderConfig, Snapshot, SnapshotLine, StripeAdapter

pytestmark = pytest.mark.live


def _conn() -> Connection:
    return Connection(id="live-test", mode="test", config=ProviderConfig(tax_mode="none", shipping_mode="none"),
                      secret_key=os.environ.get("STRIPE_TEST_SECRET_KEY", ""), webhook_secret="whsec_unused")


def _snapshot() -> Snapshot:
    order = f"LIVE-{uuid.uuid4().hex[:8]}"
    return Snapshot(order_id=order, attempt_id=f"{order}-a1", currency="USD", lines=[SnapshotLine("Live test item", 1, 100)],
                    success_url="https://example.com/ok", cancel_url="https://example.com/no",
                    expires_at=int(time.time()) + 40 * 60)


async def test_same_key_returns_the_same_session_and_it_can_be_closed():
    stripe, conn, snap = StripeAdapter(), _conn(), _snapshot()
    key = f"live-{uuid.uuid4().hex}"
    first = await stripe.create_checkout(snap, conn, key)
    try:
        again = await stripe.create_checkout(snap, conn, key)       # replay: no second payable page
        assert again.session_id == first.session_id and first.url.startswith("https://checkout.stripe.com/")
    finally:
        assert await stripe.close_checkout(first.session_id, conn) == "expired"
