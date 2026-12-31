# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Checkout attempt and payment states are separate; totals follow the tax rule."""
from __future__ import annotations

import pytest

from isp.models.payment_connection import PaymentSettings
from isp.services.domain import attempt_state as A
from isp.services.domain import payment_state as P
from isp.services.domain.order_totals import ProviderTotals, Totals, snapshot_totals, total_of, verify

EXCL = PaymentSettings(tax_mode="provider", shipping_mode="fixed", fixed_shipping=500, shipping_countries=["US"])
INCL = PaymentSettings(tax_mode="included", shipping_mode="none")


def test_attempt_moves():
    assert A.can_move(A.CREATING, A.UNKNOWN) and A.can_move(A.UNKNOWN, A.OPEN)
    assert A.can_move(A.UNKNOWN, A.FAILED_LOCAL) and not A.can_move(A.OPEN, A.FAILED_LOCAL)
    # A verified payment completes an attempt ISP had given up on.
    assert A.can_move(A.EXPIRED, A.COMPLETED) and A.can_move(A.ABANDONED, A.COMPLETED)
    assert [A.reply_status(s) for s in (A.OPEN, A.UNKNOWN, A.CREATING, A.EXPIRED)] == ["open", "pending", "pending", "failed"]


def test_payment_can_go_straight_to_paid_and_never_back():
    assert P.next_status(P.NONE, P.PAID) == P.PAID
    assert P.next_status(P.NONE, P.AUTHORIZED) == P.AUTHORIZED
    assert P.next_status(P.PAID, P.AUTHORIZED) == P.PAID          # late authorisation ignored
    assert P.next_status(P.PAID, P.FAILED) == P.PAID
    assert P.next_status(P.FAILED, P.PAID) == P.PAID
    assert P.next_status(P.PAID, P.REFUNDED) == P.REFUNDED
    assert P.next_status(P.REFUNDED, P.PAID) == P.REFUNDED


def test_tax_exclusive_total_adds_tax():
    snap = snapshot_totals(10000, EXCL)
    assert (snap.shipping, snap.prices_include_tax, snap.total) == (500, False, 10500)
    final, reason = verify(snap, "USD", "cs_1", ProviderTotals("cs_1", "usd", 10000, 0, 800, 500, 11300), EXCL)
    assert reason == "" and final.tax_added == 800 and total_of(final) == 11300


def test_tax_inclusive_total_never_adds_tax():
    t = Totals(items_amount=10000, prices_include_tax=True, tax_included=1667, shipping=0)
    assert total_of(t) == 10000
    final, reason = verify(snapshot_totals(10000, INCL), "EUR", "cs_1", ProviderTotals("cs_1", "eur", 10000, 0, 0, 0, 10000), INCL)
    assert reason == "" and final.total == 10000


@pytest.mark.parametrize("got, settings, words", [
    (ProviderTotals("cs_other", "usd", 10000, 0, 0, 500, 10500), EXCL, "another checkout"),
    (ProviderTotals("cs_1", "eur", 10000, 0, 0, 500, 10500), EXCL, "Paid in EUR"),
    (ProviderTotals("cs_1", "usd", 9000, 0, 0, 500, 9500), EXCL, "items amount"),
    (ProviderTotals("cs_1", "usd", 10000, 1000, 0, 500, 9500), EXCL, "discount"),
    (ProviderTotals("cs_1", "usd", 10000, 0, 0, 900, 10900), EXCL, "fixed rate"),
    (ProviderTotals("cs_1", "usd", 10000, 0, 0, 500, 99999), EXCL, "doesn't add up"),
    (ProviderTotals("cs_1", "usd", 10000, 0, 700, 0, 10700), INCL, "Tax was added"),
])
def test_mismatches_need_review(got, settings, words):
    _final, reason = verify(snapshot_totals(10000, settings), "USD", "cs_1", got, settings)
    assert words in reason


def test_settings_must_be_explicit_and_consistent():
    with pytest.raises(ValueError):
        PaymentSettings(shipping_mode="none")                                     # no tax rule chosen
    with pytest.raises(ValueError):
        PaymentSettings(tax_mode="none", shipping_mode="provider", shipping_countries=["US"])  # no rate ids
    with pytest.raises(ValueError):
        PaymentSettings(tax_mode="none", shipping_mode="fixed", fixed_shipping=100)            # no countries
    with pytest.raises(ValueError):
        PaymentSettings(tax_mode="none", shipping_mode="none", default_currency="XYZ")
