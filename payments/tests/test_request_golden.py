# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""The same snapshot must give exactly the same Stripe parameters, in the same order, as the
code did before it became this library (fixtures recorded from ISP at 3a374b9)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from checkout_adapters import Connection, ProviderConfig, Snapshot, SnapshotLine
from checkout_adapters.stripe import session_form

FIXTURES = json.loads((Path(__file__).parent / "fixtures" / "stripe_session_forms.json").read_text())


def build(case: dict) -> tuple[Snapshot, Connection]:
    snap = case["snapshot"]
    snapshot = Snapshot(order_id=snap["order_id"], attempt_id=snap["attempt_id"], currency=snap["currency"],
                        lines=[SnapshotLine(*line) for line in snap["lines"]],
                        success_url=snap["success_url"], cancel_url=snap["cancel_url"],
                        cart_id=snap.get("cart_id", ""), expires_at=snap.get("expires_at", 0))
    conn = Connection(id="c", mode="test", config=ProviderConfig(**case["config"]),
                      secret_key="sk_test_x", webhook_secret="whsec_x")
    return snapshot, conn


def test_fixtures_cover_every_tax_and_shipping_mode():
    seen = {(c["config"]["tax_mode"], c["config"]["shipping_mode"]) for c in FIXTURES["cases"]}
    assert {t for t, _ in seen} == {"provider", "included", "none"}
    assert {s for _, s in seen} == {"provider", "fixed", "none"}


@pytest.mark.parametrize("case", FIXTURES["cases"], ids=[c["name"] for c in FIXTURES["cases"]])
def test_session_form_matches_the_recorded_request(case):
    snapshot, conn = build(case)
    assert [list(p) for p in session_form(snapshot, conn)] == case["form"]
