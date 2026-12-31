# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Shopping cart API models (``routers/cart.py``). Money is an integer in the
currency's minor unit (cents, whole yen, fils; see models/money.py); the
``*_cents`` names are kept for compatibility."""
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
    # Kept while the line exists; a product removed and added again is a new line.
    line_id:          str = ""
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
    # The store the cart belongs to ('' for a legacy cart not yet claimed).
    store_id:       str = ""
    # Goes up on every change; checkout uses it to tell one cart state from the next.
    version:        int = 0
    currency:       str = ""
    # Digits after the decimal point in this currency (JPY 0, USD 2, KWD 3).
    currency_exponent: int = 2
    items:          list[CartLine] = Field(default_factory=list)
    item_count:     int = 0
    subtotal_cents: int = 0


class CartCreateIn(BaseModel):
    """Optional: the page the cart is for, which binds it to that page's store."""
    page_id: str | None = Field(default=None, min_length=1, max_length=64)


class CartClaimIn(BaseModel):
    page_id: str = Field(min_length=1, max_length=64)


class CartClaim(BaseModel):
    """The cart for the page's store, and every store's cart id after a legacy cart was split."""
    cart:  Cart
    carts: dict[str, str] = Field(default_factory=dict)
