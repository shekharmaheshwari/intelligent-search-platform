# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Checkout API models (routers/checkout.py, routers/orders.py). Money in minor units."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class CheckoutIn(BaseModel):
    page_id:         str = Field(min_length=1, max_length=64)
    # Same request retried (double click, reload) → same attempt.
    idempotency_key: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class AttemptReply(BaseModel):
    """open: go to url. pending: still being made, ask again. failed: start again."""
    status:     Literal["open", "pending", "failed"]
    attempt_id: str
    url:        str = ""
    message:    str = ""


class CheckoutAvailable(BaseModel):
    ready: bool


class OrderStatus(BaseModel):
    order_id:    str
    status:      str
    total_minor: int
    currency:    str


class OrderLine(BaseModel):
    line_id:    str
    index_id:   str
    doc_id:     str
    title:      str
    quantity:   int
    unit_price: int


class Order(BaseModel):
    id:                 str
    store_id:           str
    connection_id:      str
    cart_id:            str = ""
    page_id:            str
    currency:           str
    prices_include_tax: bool
    items_amount:       int
    discount:           int
    tax_included:       int
    tax_added:          int
    shipping:           int
    total:              int
    provider_total:     int | None = None
    provider_payment_id: str = ""       # the provider's payment reference (e.g. Stripe pi_…)
    provider_mode:      str = ""        # test | live, for linking to the provider's dashboard
    payment_status:     str
    attempt_status:     str = ""
    needs_review:       bool = False
    review_reason:      str = ""
    late_payment:       bool = False
    created_at:         str = ""
    lines:              list[OrderLine] = Field(default_factory=list)
    # Units in the order; filled in lists too, where ``lines`` is left out.
    item_count:         int = 0
