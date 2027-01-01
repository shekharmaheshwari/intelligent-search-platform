# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Payment adapters now live in the checkout-adapters library; this path stays for compatibility.

``adapter``, ``register`` and ``_ADAPTERS`` are the library's own objects, so registering a
provider here registers it everywhere."""
from __future__ import annotations

from checkout_adapters import _ADAPTERS, PaymentAdapter, StripeAdapter, adapter, register

__all__ = ["PaymentAdapter", "StripeAdapter", "adapter", "register", "_ADAPTERS"]
