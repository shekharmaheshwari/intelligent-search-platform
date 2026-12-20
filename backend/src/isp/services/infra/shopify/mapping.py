# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Shopify product → ISP document.

Storefront products and Admin API nodes both map to: title, plain-text
description, product URL, ``price`` (lowest variant, float), vendor,
product_type, tags, images, availability (``available`` and ``in_stock``) and
one list field per product option (``size``, ``color`` …), so the Site
Builder's default card fields work as-is.
"""
from __future__ import annotations

import html as html_lib
import re
from typing import Any

# Field names an option can't take (it becomes option_<name> instead).
_RESERVED = {"id", "title", "content", "url", "source_type", "indexed_at", "metadata", "vec",
             "price", "compare_at_price", "currency", "vendor", "product_type", "tags", "images",
             "image", "available", "in_stock", "skus", "handle", "created_at", "updated_at", "published_at"}

_TAG = re.compile(r"<[^>]+>")
_SPACE = re.compile(r"\s+")


def plain_text(body_html: str | None) -> str:
    """Description HTML as plain text."""
    text = _TAG.sub(" ", body_html or "")
    return _SPACE.sub(" ", html_lib.unescape(text)).strip()


def _num(v: Any) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _field_name(option: str) -> str:
    name = re.sub(r"[^a-z0-9]+", "_", option.lower()).strip("_")
    if not name or name in _RESERVED:
        name = f"option_{name}" if name else ""
    return name


def to_document(p: dict, host: str) -> dict | None:
    """
    One ISP document from a storefront product or an Admin API product node.

    Returns None for a product without a title.
    """
    admin = "legacyResourceId" in p
    title = str(p.get("title") or "").strip()
    if not title:
        return None
    handle = p.get("handle") or ""

    if admin:
        variants = (p.get("variants") or {}).get("nodes") or []
        images = [n["image"]["url"] for n in (p.get("media") or {}).get("nodes") or []
                  if isinstance(n, dict) and (n.get("image") or {}).get("url")]
        options = [(o.get("name") or "", [v.get("name") for v in o.get("optionValues") or []])
                   for o in p.get("options") or []]
        available = any(v.get("availableForSale") for v in variants)
        compare = [_num(v.get("compareAtPrice")) for v in variants]
        url = p.get("onlineStoreUrl") or f"https://{host}/products/{handle}"
        description = p.get("descriptionHtml")
        currency = ((p.get("priceRangeV2") or {}).get("minVariantPrice") or {}).get("currencyCode")
        pid = p.get("legacyResourceId")
    else:
        variants = p.get("variants") or []
        images = [i.get("src") for i in p.get("images") or [] if isinstance(i, dict) and i.get("src")]
        options = [(o.get("name") or "", o.get("values") or []) for o in p.get("options") or []]
        available = any(v.get("available") for v in variants)
        compare = [_num(v.get("compare_at_price")) for v in variants]
        url = f"https://{host}/products/{handle}"
        description = p.get("body_html")
        currency = None
        pid = p.get("id")

    prices = [x for x in (_num(v.get("price")) for v in variants) if x is not None]
    tags = p.get("tags") or []
    if isinstance(tags, str):                     # older storefronts: "a, b, c"
        tags = [t.strip() for t in tags.split(",")]

    doc: dict[str, Any] = {
        "id": str(pid or handle),
        "title": title,
        "content": plain_text(description),
        "url": url,
        "source_type": "shopify",
        "handle": handle,
        "vendor": p.get("vendor") or "",
        "product_type": (p.get("productType") if admin else p.get("product_type")) or "",
        "tags": [str(t) for t in tags if str(t).strip()],
        "images": images,
        "available": available,
        "in_stock": available,                    # what the Site Builder's cards read
        "skus": [v["sku"] for v in variants if v.get("sku")],
    }
    if images:
        doc["image"] = images[0]
    if prices:
        doc["price"] = float(min(prices))
        higher = [c for c in compare if c is not None and c > doc["price"]]
        if higher:
            doc["compare_at_price"] = float(max(higher))
    if currency:
        doc["currency"] = currency
    for key in ("created_at", "updated_at", "published_at"):
        val = p.get(key) or p.get(re.sub(r"_(\w)", lambda m: m.group(1).upper(), key))
        if val:
            doc[key] = str(val)
    for name, values in options:
        field = _field_name(name)
        vals = [str(v) for v in values if v not in (None, "") and str(v) != "Default Title"]
        if field and vals and field not in doc:
            doc[field] = vals
    return doc
