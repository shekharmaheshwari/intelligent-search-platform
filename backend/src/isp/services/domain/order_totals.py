# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
An order's totals, in the currency's minor unit, and the check of what a
provider reports against them.

  Tax exclusive:  total = items - discount + tax_added + shipping
  Tax inclusive:  total = items - discount + shipping   (tax_included is display only)

Round 1 allows no discounts: any discount means the order needs review.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from isp.models.payment_connection import PaymentSettings


@dataclass(frozen=True)
class Totals:
    items_amount: int
    prices_include_tax: bool
    discount: int = 0
    tax_included: int = 0
    tax_added: int = 0
    shipping: int = 0

    @property
    def total(self) -> int:
        return total_of(self)


def total_of(t: Totals) -> int:
    base = t.items_amount - t.discount + t.shipping
    return base if t.prices_include_tax else base + t.tax_added


def snapshot_totals(items_amount: int, s: PaymentSettings) -> Totals:
    """Totals before payment: provider-worked-out tax and shipping come later, from the verified event."""
    return Totals(items_amount=items_amount, prices_include_tax=s.tax_mode == "included",
                  shipping=s.fixed_shipping if s.shipping_mode == "fixed" else 0)


@dataclass(frozen=True)
class ProviderTotals:
    """What a verified provider event says was charged, for one session."""
    session_id: str
    currency: str
    items_amount: int
    discount: int
    tax: int
    shipping: int
    total: int


def verify(snapshot: Totals, currency: str, session_id: str, got: ProviderTotals,
           s: PaymentSettings) -> tuple[Totals, str]:
    """(final totals, review reason). An empty reason means everything matched."""
    if got.session_id != session_id:
        return snapshot, "The payment is for another checkout session"
    if got.currency.upper() != currency.upper():
        return snapshot, f"Paid in {got.currency.upper()}, order is in {currency.upper()}"
    if got.items_amount != snapshot.items_amount:
        return snapshot, "The items amount paid differs from the order"
    if got.discount:
        return snapshot, "A discount was applied at the payment page; discounts aren't allowed yet"
    if got.tax and s.tax_mode != "provider":
        return snapshot, "Tax was added at the payment page, but this store's prices aren't set up for that"
    if s.shipping_mode == "fixed" and got.shipping != s.fixed_shipping:
        return snapshot, "Shipping paid differs from the store's fixed rate"
    if s.shipping_mode == "none" and got.shipping:
        return snapshot, "Shipping was charged, but this store has no shipping"
    final = replace(snapshot, tax_added=0 if snapshot.prices_include_tax else got.tax,
                    tax_included=got.tax if snapshot.prices_include_tax else 0, shipping=got.shipping)
    if total_of(final) != got.total:
        return final, "The amount paid doesn't add up to the order total"
    return final, ""
