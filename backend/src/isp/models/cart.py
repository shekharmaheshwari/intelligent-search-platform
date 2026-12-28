# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Shopping cart API models (``routers/cart.py``). Money is integer cents."""
from __future__ import annotations

from pydantic import BaseModel, Field

MAX_QUANTITY = 99
MAX_LINES = 50


class CartItemIn(BaseModel):
    """Add an item from a published page. The page decides which fields hold the price."""
    page_id:  str = Field(min_length=1, max_length=64)
    index_id: str = Field(min_length=1, max_length=64)
    doc_id:   str = Field(min_length=1, max_length=256)
    quantity: int = Field(default=1, ge=1, le=MAX_QUANTITY)


class CartQuantityIn(BaseModel):
    """Set a line's quantity; 0 removes it."""
    index_id: str = Field(min_length=1, max_length=64)
    doc_id:   str = Field(min_length=1, max_length=256)
    quantity: int = Field(ge=0, le=MAX_QUANTITY)


class CartLine(BaseModel):
    index_id:         str
    doc_id:           str
    page_id:          str
    quantity:         int
    unit_price_cents: int
    line_total_cents: int
    title:            str = ""
    image:            str = ""
    url:              str = ""


class Cart(BaseModel):
    id:             str
    currency:       str = ""
    items:          list[CartLine] = Field(default_factory=list)
    item_count:     int = 0
    subtotal_cents: int = 0
