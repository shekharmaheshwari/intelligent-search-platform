# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""ISP's payment code now comes from the checkout-adapters library. The old import paths still
work and are the library's own objects, and ISP's settings map onto the provider config exactly."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import checkout_adapters
from checkout_adapters import Connection, ProviderConfig, Snapshot, SnapshotLine
from checkout_adapters.stripe import session_form
from isp.models.payment_connection import PaymentSettings

FIXTURES = Path(__file__).resolve().parents[5] / "payments" / "tests" / "fixtures" / "stripe_session_forms.json"


def test_old_import_paths_are_the_library_objects():
    from isp.services.infra import payments
    from isp.services.infra.payments import base, stripe
    from isp.services.domain import order_totals
    assert payments.adapter is checkout_adapters.adapter and payments._ADAPTERS is checkout_adapters._ADAPTERS
    assert base.Connection is checkout_adapters.Connection and base.ProviderEvent is checkout_adapters.ProviderEvent
    assert stripe.StripeAdapter is checkout_adapters.StripeAdapter and stripe.session_form is session_form
    assert order_totals.ProviderTotals is checkout_adapters.ProviderTotals


def test_registering_through_the_old_path_registers_in_the_library():
    from isp.services.infra import payments
    real = payments.adapter("stripe")

    class Fake:
        name = "stripe"
    try:
        payments.register(Fake())
        assert isinstance(checkout_adapters.adapter("stripe"), Fake)
    finally:
        payments.register(real)


def test_provider_config_keeps_only_provider_fields():
    s = PaymentSettings(tax_mode="provider", shipping_mode="provider", shipping_rate_ids=["shr_a"],
                        shipping_countries=["US", "CA"], stock_policy="allow", default_currency="EUR")
    c = s.to_provider_config()
    assert c == ProviderConfig(tax_mode="provider", shipping_mode="provider", fixed_shipping=0,
                               shipping_rate_ids=("shr_a",), shipping_countries=("US", "CA"))
    assert not hasattr(c, "stock_policy") and not hasattr(c, "default_currency")


def test_provider_config_does_not_follow_later_changes_to_the_settings():
    s = PaymentSettings(tax_mode="none", shipping_mode="fixed", fixed_shipping=300, shipping_countries=["US"])
    c = s.to_provider_config()
    s.shipping_countries.append("CA")
    assert c.shipping_countries == ("US",)


@pytest.mark.skipif(not FIXTURES.exists(), reason="golden fixtures live with the library in this repo")
def test_isp_settings_give_the_recorded_stripe_requests():
    for case in json.loads(FIXTURES.read_text())["cases"]:
        snap = case["snapshot"]
        snapshot = Snapshot(order_id=snap["order_id"], attempt_id=snap["attempt_id"], currency=snap["currency"],
                            lines=[SnapshotLine(*line) for line in snap["lines"]], success_url=snap["success_url"],
                            cancel_url=snap["cancel_url"], cart_id=snap.get("cart_id", ""), expires_at=snap.get("expires_at", 0))
        conn = Connection(id="c", mode="test", config=PaymentSettings(**case["config"]).to_provider_config(),
                          secret_key="sk_test_x", webhook_secret="whsec_x")
        assert [list(p) for p in session_form(snapshot, conn)] == case["form"], case["name"]
