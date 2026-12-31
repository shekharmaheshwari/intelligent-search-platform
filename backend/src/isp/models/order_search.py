# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Filters and result page for searching orders (the console's Orders page)."""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from isp.models.checkout import Order

# Same buckets the console shows as status chips.
OrderStatusFilter = Literal["all", "pending", "authorized", "paid", "failed", "refunded", "review", "late"]
OrderSort = Literal["newest", "oldest", "total_high", "total_low"]


class OrderFilters(BaseModel):
    q:        str = Field("", max_length=100)   # order number, Stripe payment id or product name
    status:   OrderStatusFilter = "all"
    store_id: str | None = Field(None, max_length=64)
    since:    date | None = None                 # placed on or after (inclusive)
    until:    date | None = None                 # placed on or before (inclusive)
    sort:     OrderSort = "newest"
    offset:   int = Field(0, ge=0, le=100_000)
    limit:    int = Field(50, ge=1, le=100)


class OrderPage(BaseModel):
    items:  list[Order]
    total:  int           # matching orders, for paging
    offset: int
    limit:  int
