# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""What a verified provider event says was charged. Checking it against an order is the application's job."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProviderTotals:
    """What a verified provider event says was charged, for one session (minor units)."""
    session_id: str
    currency: str
    items_amount: int
    discount: int
    tax: int
    shipping: int
    total: int
