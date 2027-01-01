# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
What a payment provider needs to know about tax and shipping to build a payment
page. Only provider-facing settings live here: business rules such as stock
handling or a default currency belong to the calling application.

ProviderConfig is deeply immutable (tuples, frozen), so a config captured for
an order can be reused for every retry without changing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

TaxMode = Literal["provider", "included", "none"]
ShippingMode = Literal["provider", "fixed", "none"]

_TAX = ("provider", "included", "none")
_SHIPPING = ("provider", "fixed", "none")


@dataclass(frozen=True)
class ProviderConfig:
    # provider: the payment page adds tax (prices exclude it); included: prices
    # already include tax; none: no tax.
    tax_mode: TaxMode
    # provider: the provider's own shipping rates; fixed: one rate; none.
    shipping_mode: ShippingMode
    # Minor units, used when shipping_mode is "fixed".
    fixed_shipping: int = 0
    # Provider shipping rate ids, used when shipping_mode is "provider".
    shipping_rate_ids: tuple[str, ...] = field(default=())
    # Countries the payment page asks a shipping address for (ISO 3166 alpha-2).
    shipping_countries: tuple[str, ...] = field(default=())

    def __post_init__(self) -> None:
        if self.tax_mode not in _TAX:
            raise ValueError(f"tax_mode must be one of {_TAX}")
        if self.shipping_mode not in _SHIPPING:
            raise ValueError(f"shipping_mode must be one of {_SHIPPING}")
        if isinstance(self.fixed_shipping, bool) or not isinstance(self.fixed_shipping, int) or self.fixed_shipping < 0:
            raise ValueError("fixed_shipping must be a non-negative integer (minor units)")
        # Accept any iterable of strings, store tuples: nothing inside can change later.
        for name in ("shipping_rate_ids", "shipping_countries"):
            value = getattr(self, name)
            if isinstance(value, str):
                raise ValueError(f"{name} must be a sequence of strings, not a string")
            items = tuple(value)
            if not all(isinstance(v, str) for v in items):
                raise ValueError(f"{name} must contain strings")
            object.__setattr__(self, name, items)
