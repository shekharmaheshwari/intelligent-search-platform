# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
What an indexed document says about its stock, from the usual field names.

- yes/no:  ``in_stock``, ``available`` (true/false, or "true"/"false")
- counts:  ``stock``, ``inventory``, ``inventory_quantity``, ``stock_quantity``
- words:   ``availabilityStatus``, ``availability``, ``availability_status``,
           ``stock_status`` ("In Stock", "Low Stock", "Out of Stock", "sold out"…)

The first kind found wins, in that order. Nothing recognisable: unknown (None),
which the cart treats as available and checkout with stock policy "block"
refuses. The Site Builder card reads the same fields (lib/helpers/stockFields.ts).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

_YES_NO = ("in_stock", "available")
_COUNTS = ("stock", "inventory", "inventory_quantity", "stock_quantity")
_WORDS = ("availabilityStatus", "availability", "availability_status", "stock_status")
_OUT = {"out of stock", "outofstock", "out_of_stock", "sold out", "soldout", "unavailable", "discontinued"}
_IN = {"in stock", "instock", "in_stock", "available", "low stock", "limited stock", "few left"}


@dataclass(frozen=True)
class IndexedStock:
    available: bool | None = None      # None: the index doesn't say
    quantity: int | None = None        # units left, when the index has a count


def _yes_no(v: Any) -> bool | None:
    if isinstance(v, bool):
        return v
    if isinstance(v, str) and v.strip().lower() in ("true", "false"):
        return v.strip().lower() == "true"
    return None


def _count(v: Any) -> int | None:
    if isinstance(v, bool) or v is None:
        return None
    try:
        n = int(float(v))
    except (TypeError, ValueError):
        return None
    return max(n, 0)


def _meta(doc: dict) -> dict:
    m = doc.get("metadata")
    if isinstance(m, str):
        try:
            m = json.loads(m)
        except ValueError:
            return {}
    return m if isinstance(m, dict) else {}


def read(doc: dict) -> IndexedStock:
    """Reads the document's own fields, then its ``metadata`` (like the storefront card)."""
    meta = _meta(doc)
    get = lambda name: doc.get(name) if doc.get(name) is not None else meta.get(name)   # noqa: E731
    for name in _YES_NO:
        if (b := _yes_no(get(name))) is not None:
            return IndexedStock(available=b)
    for name in _COUNTS:
        if (n := _count(get(name))) is not None:
            return IndexedStock(available=n > 0, quantity=n)
    for name in _WORDS:
        word = str(get(name) or "").strip().lower()
        if word in _OUT:
            return IndexedStock(available=False)
        if word in _IN:
            return IndexedStock(available=True)
    return IndexedStock()
