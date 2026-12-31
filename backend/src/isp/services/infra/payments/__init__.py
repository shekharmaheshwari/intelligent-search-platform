# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Payment system adapters, by provider name (see base.py)."""
from __future__ import annotations

from isp.services.infra.payments.base import PaymentAdapter
from isp.services.infra.payments.stripe import StripeAdapter

_ADAPTERS: dict[str, PaymentAdapter] = {"stripe": StripeAdapter()}


def adapter(provider: str) -> PaymentAdapter:
    try:
        return _ADAPTERS[provider]
    except KeyError:
        raise ValueError(f"No payment adapter for '{provider}'") from None


def register(a: PaymentAdapter) -> None:
    """Add or replace an adapter (tests use this for a fake provider)."""
    _ADAPTERS[a.name] = a
