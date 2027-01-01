# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
checkout-adapters: provider-neutral hosted checkout.

The library creates and closes hosted payment pages, verifies webhooks and
turns provider events into a common ProviderEvent. It stores nothing: the
application owns carts, orders, its database, where keys are kept and when
to reconcile.

    from checkout_adapters import Connection, ProviderConfig, Snapshot, SnapshotLine, adapter

Adapters are looked up by provider name; ``register`` adds or replaces one.
"""
from __future__ import annotations

from checkout_adapters.base import (
    Closed, Connection, DefiniteFailure, EventKind, InvalidEvent, OutcomeUnknown, PaymentAdapter, ProviderEvent,
    SessionOpen, Snapshot, SnapshotLine,
)
from checkout_adapters.config import ProviderConfig, ShippingMode, TaxMode
from checkout_adapters.stripe import StripeAdapter
from checkout_adapters.totals import ProviderTotals

__version__ = "0.1.0"

__all__ = [
    "Closed", "Connection", "DefiniteFailure", "EventKind", "InvalidEvent", "OutcomeUnknown", "PaymentAdapter",
    "ProviderConfig", "ProviderEvent", "ProviderTotals", "SessionOpen", "ShippingMode", "Snapshot", "SnapshotLine",
    "StripeAdapter", "TaxMode", "adapter", "register", "__version__",
]

_ADAPTERS: dict[str, PaymentAdapter] = {"stripe": StripeAdapter()}


def adapter(provider: str) -> PaymentAdapter:
    try:
        return _ADAPTERS[provider]
    except KeyError:
        raise ValueError(f"No payment adapter for '{provider}'") from None


def register(a: PaymentAdapter) -> None:
    """Add or replace an adapter (tests use this for a fake provider)."""
    _ADAPTERS[a.name] = a
