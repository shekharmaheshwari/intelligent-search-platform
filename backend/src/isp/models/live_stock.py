# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Live stock & price settings for an index (``routers/live_stock.py``).

The cart asks the store's real API for an item's stock and price on every add
and quantity change, instead of trusting the indexed copy.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from isp.models.index import RestAuthConfig

# RestAuthConfig fields that hold secrets: stored encrypted, never returned.
AUTH_SECRET_FIELDS = ("key_value", "client_secret", "password", "refresh_token")


class LiveStockConfig(BaseModel):
    """
    - ``none``: use the index's own fields (the default).
    - ``shopify``: the store's public product endpoint, found from the index's
      Shopify connector and the document's ``handle``.
    - ``rest``: the owner's inventory API. ``{id}`` in the URL or body is the
      document id; the paths say where the answer keeps each value.
    """
    source: Literal["none", "shopify", "rest"] = "none"

    url:     str = ""
    method:  Literal["GET", "POST", "PUT"] = "GET"
    headers: dict[str, str] = Field(default_factory=dict)
    body:    str = ""
    auth:    RestAuthConfig = Field(default_factory=RestAuthConfig)

    available_path: str = ""
    quantity_path:  str = ""
    price_path:     str = ""
    currency_path:  str = ""

    timeout_s: float = Field(default=1.5, ge=0.2, le=10)
    cache_s:   int   = Field(default=5, ge=0, le=300)
    # When the API can't be reached: use the indexed values, or refuse the cart change.
    on_error:  Literal["allow", "refuse"] = "allow"


class LiveStockUpdate(LiveStockConfig):
    """Save body. In ``auth``, a secret sent as null keeps the saved one; "" removes it."""
    auth: dict[str, Any] | None = None   # type: ignore[assignment]


class LiveStockTest(BaseModel):
    doc_id: str = Field(min_length=1, max_length=256)


class LiveStockResult(BaseModel):
    """What the live lookup read for one item."""
    available:   bool | None = None
    quantity:    int | None = None
    price_cents: int | None = None
    currency:    str = ""
    source:      str = ""
    elapsed_ms:  int = 0
