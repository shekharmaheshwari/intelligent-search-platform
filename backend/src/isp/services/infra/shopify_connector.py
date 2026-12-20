# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Shopify connector: read a store's products and return ISP documents.

Two ways in, chosen by whether an Admin API access token is set:

* **Storefront (no token)** — the public ``/products.json`` most Shopify stores
  serve, paged with ``?limit=250&page=N``. Only published products.
* **Admin API (token)** — the GraphQL Admin API with ``X-Shopify-Access-Token``
  (a custom app's token with ``read_products``). Works when the storefront hides
  ``/products.json``; reads active products, cursor-paged.

Both shapes are mapped by :func:`to_document` to the same document: title, plain
text description, product URL, ``price`` (lowest variant, float), vendor,
product_type, tags, images, availability and one list field per product option
(``size``, ``color`` …), so the Site Builder's default card fields work as-is.

Pure infrastructure: no router or domain imports.
"""
from __future__ import annotations

import asyncio
import html as html_lib
import logging
import re
from typing import Any
from urllib.parse import urlsplit

import httpx

from isp.models import ShopifyConnectorConfig

log = logging.getLogger(__name__)

_PAGE_SIZE = 250                  # storefront /products.json maximum
_GQL_PAGE_SIZE = 20               # keeps each GraphQL query well under Shopify's cost limit
_MAX_RETRIES = 5
_TIMEOUT = 30
_RESERVED = {"id", "title", "content", "url", "source_type", "indexed_at", "metadata", "vec",
             "price", "compare_at_price", "currency", "vendor", "product_type", "tags", "images",
             "image", "available", "in_stock", "skus", "handle", "created_at", "updated_at", "published_at"}

_GQL_PRODUCTS = """
query Products($first: Int!, $after: String, $query: String) {
  products(first: $first, after: $after, query: $query, sortKey: ID) {
    pageInfo { hasNextPage endCursor }
    nodes {
      id legacyResourceId title handle descriptionHtml vendor productType tags
      createdAt updatedAt publishedAt onlineStoreUrl
      options { name optionValues { name } }
      media(first: 5) { nodes { ... on MediaImage { image { url } } } }
      variants(first: 25) {
        pageInfo { hasNextPage endCursor }
        nodes { price compareAtPrice sku availableForSale }
      }
      priceRangeV2 { minVariantPrice { currencyCode } }
    }
  }
}
"""

# Remaining variants of a product with more than the first page (price, stock and
# SKUs are worked out from every variant, not just the first 25).
_GQL_VARIANTS = """
query Variants($id: ID!, $after: String) {
  product(id: $id) {
    variants(first: 100, after: $after) {
      pageInfo { hasNextPage endCursor }
      nodes { price compareAtPrice sku availableForSale }
    }
  }
}
"""
_VARIANT_PAGE_SIZE = 100


# ── Store URL ────────────────────────────────────────────────────────────────

def store_host(store_url: str) -> str:
    """
    Host name for a store given as ``mystore``, ``mystore.myshopify.com`` or any
    storefront URL (``https://shop.example.com/collections/x``).

    Raises:
        ValueError: If nothing usable is left.
    """
    raw = (store_url or "").strip()
    if not raw:
        raise ValueError("Store URL is required")
    host = urlsplit(raw if "//" in raw else f"//{raw}").hostname or ""
    if not host:
        raise ValueError(f"Not a store URL: {store_url}")
    return host if "." in host else f"{host}.myshopify.com"


# ── Mapping ──────────────────────────────────────────────────────────────────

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


# ── Fetching ─────────────────────────────────────────────────────────────────

def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=True,
                             headers={"User-Agent": "ISP-Shopify-Connector/1.0", "Accept": "application/json"})


async def _send(client: httpx.AsyncClient, method: str, url: str, **kw) -> httpx.Response:
    """Request with backoff on 429 / 5xx (Retry-After honoured)."""
    for attempt in range(_MAX_RETRIES + 1):
        r = await client.request(method, url, **kw)
        if (r.status_code == 429 or r.status_code >= 500) and attempt < _MAX_RETRIES:
            try:
                wait = float(r.headers.get("retry-after", ""))
            except ValueError:
                wait = 2.0 * (attempt + 1)
            await asyncio.sleep(min(wait, 30.0))
            continue
        return r
    return r


async def _storefront_products(client: httpx.AsyncClient, host: str, limit: int) -> list[dict]:
    out: list[dict] = []
    page = 1
    while True:
        r = await _send(client, "GET", f"https://{host}/products.json",
                        params={"limit": _PAGE_SIZE, "page": page})
        if r.status_code in (401, 403, 404):
            raise ValueError(
                f"{host} does not share /products.json (HTTP {r.status_code}). "
                "Add an Admin API access token to read this store.")
        r.raise_for_status()
        try:
            batch = r.json().get("products") or []
        except ValueError as exc:
            raise ValueError(f"{host} did not return Shopify product JSON — is it a Shopify store?") from exc
        out.extend(batch)
        if len(batch) < _PAGE_SIZE or (limit and len(out) >= limit):
            return out
        page += 1


async def _admin_products(client: httpx.AsyncClient, host: str, cfg: ShopifyConnectorConfig,
                          limit: int) -> list[dict]:
    url = f"https://{host}/admin/api/{cfg.api_version}/graphql.json"
    headers = {"X-Shopify-Access-Token": cfg.access_token, "Content-Type": "application/json"}
    query = None if cfg.include_drafts else "status:active"
    out: list[dict] = []
    after: str | None = None
    throttled = 0
    while True:
        r = await _send(client, "POST", url, headers=headers, json={
            "query": _GQL_PRODUCTS, "variables": {"first": _GQL_PAGE_SIZE, "after": after, "query": query}})
        if r.status_code in (401, 403):
            raise ValueError(f"Shopify rejected the access token (HTTP {r.status_code}). "
                             "It needs the read_products scope.")
        if r.status_code == 404:
            raise ValueError(f"No Shopify Admin API at {host} — use the store's myshopify.com address.")
        r.raise_for_status()
        body = r.json()
        errors = body.get("errors") or []
        if errors:
            if any((e.get("extensions") or {}).get("code") == "THROTTLED" for e in errors) \
                    and throttled < _MAX_RETRIES:
                throttled += 1
                await asyncio.sleep(2.0 * throttled)
                continue
            raise ValueError(f"Shopify API error: {errors[0].get('message', errors[0])}")
        throttled = 0
        products = (body.get("data") or {}).get("products") or {}
        nodes = products.get("nodes") or []
        for node in nodes:
            await _complete_variants(client, url, headers, node)
        out.extend(nodes)
        info = products.get("pageInfo") or {}
        if not info.get("hasNextPage") or (limit and len(out) >= limit):
            return out
        after = info.get("endCursor")


async def _graphql(client: httpx.AsyncClient, url: str, headers: dict, query: str, variables: dict) -> dict:
    """One Admin API call, retried while Shopify reports THROTTLED; returns ``data``."""
    for attempt in range(_MAX_RETRIES + 1):
        r = await _send(client, "POST", url, headers=headers, json={"query": query, "variables": variables})
        r.raise_for_status()
        body = r.json()
        errors = body.get("errors") or []
        if not errors:
            return body.get("data") or {}
        throttled = any((e.get("extensions") or {}).get("code") == "THROTTLED" for e in errors)
        if not throttled or attempt == _MAX_RETRIES:
            raise ValueError(f"Shopify API error: {errors[0].get('message', errors[0])}")
        await asyncio.sleep(2.0 * (attempt + 1))
    return {}


async def _complete_variants(client: httpx.AsyncClient, url: str, headers: dict, node: dict) -> None:
    """Fetch the rest of a product's variants when the first page didn't hold them all."""
    variants = node.get("variants") or {}
    info = variants.get("pageInfo") or {}
    nodes = list(variants.get("nodes") or [])
    after = info.get("endCursor")
    while info.get("hasNextPage") and node.get("id") and after:
        data = await _graphql(client, url, headers, _GQL_VARIANTS, {"id": node["id"], "after": after})
        page = ((data.get("product") or {}).get("variants")) or {}
        nodes.extend(page.get("nodes") or [])
        info = page.get("pageInfo") or {}
        after = info.get("endCursor")
    node["variants"] = {"nodes": nodes}


async def fetch_raw_items(cfg: ShopifyConnectorConfig) -> list[dict]:
    """Products as Shopify returns them (storefront JSON or Admin API nodes)."""
    host = store_host(cfg.store_url)
    limit = cfg.max_products or 0
    async with _client() as client:
        try:
            items = await (_admin_products(client, host, cfg, limit) if cfg.access_token
                           else _storefront_products(client, host, limit))
        except httpx.HTTPError as exc:
            raise ValueError(f"Could not reach {host}: {exc}") from exc
    return items[:limit] if limit else items


async def fetch_and_parse(cfg: ShopifyConnectorConfig) -> list[dict]:
    """
    ISP documents for the store's products.

    Raises:
        ValueError: Bad store URL, store unreachable, or token rejected.
    """
    host = store_host(cfg.store_url)
    raw = await fetch_raw_items(cfg)
    docs = [d for d in (to_document(p, host) for p in raw if isinstance(p, dict)) if d]
    if not cfg.include_unavailable:
        docs = [d for d in docs if d.get("available")]
    log.info("Shopify %s: %d products (%s)", host, len(docs), "admin" if cfg.access_token else "storefront")
    return docs
