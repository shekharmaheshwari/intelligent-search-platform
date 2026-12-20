# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""The GraphQL Admin API: products cursor-paged, plus each product's remaining variants."""
from __future__ import annotations

import httpx

from collections.abc import AsyncIterator

from isp.models import ShopifyConnectorConfig
from isp.services.infra.shopify import client

PAGE_SIZE = 20                    # keeps each GraphQL query well under Shopify's cost limit
VARIANT_PAGE_SIZE = 100

PRODUCTS_QUERY = """
query Products($first: Int!, $after: String, $query: String) {
  products(first: $first, after: $after, query: $query, sortKey: ID) {
    pageInfo { hasNextPage endCursor }
    nodes {
      id legacyResourceId title handle descriptionHtml vendor productType tags status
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
VARIANTS_QUERY = """
query Variants($id: ID!, $after: String) {
  product(id: $id) {
    variants(first: 100, after: $after) {
      pageInfo { hasNextPage endCursor }
      nodes { price compareAtPrice sku availableForSale }
    }
  }
}
"""


def endpoint(host: str, api_version: str) -> str:
    return f"https://{host}/admin/api/{api_version}/graphql.json"


def search_query(cfg: ShopifyConnectorConfig, updated_since: str | None = None) -> str | None:
    """
    Product search for a run. A full scan reads active products only (unless
    ``include_drafts``). An incremental one reads every product changed since
    ``updated_since`` whatever its status, so products that were archived or
    turned into drafts come back too and can be removed from the index.
    """
    if updated_since:
        return f"updated_at:>'{updated_since}'"
    return None if cfg.include_drafts else "status:active"


async def iter_pages(http: httpx.AsyncClient, host: str, cfg: ShopifyConnectorConfig, limit: int, *,
                     updated_since: str | None = None,
                     stats: client.Stats | None = None) -> AsyncIterator[list[dict]]:
    """Product nodes one page at a time, each with every variant; stops at ``limit`` (0 = all)."""
    url = endpoint(host, cfg.api_version)
    headers = {"X-Shopify-Access-Token": cfg.access_token or "", "Content-Type": "application/json"}
    throttle = client.throttle_for(host)
    query = search_query(cfg, updated_since)
    after: str | None = None
    seen = 0
    while True:
        body = await client.graphql_body(http, url, headers, PRODUCTS_QUERY,
                                         {"first": PAGE_SIZE, "after": after, "query": query},
                                         throttle=throttle, stats=stats)
        products = (body.get("data") or {}).get("products") or {}
        nodes = products.get("nodes") or []
        if limit:                                  # don't fetch variants for products past max_products
            nodes = nodes[:max(limit - seen, 0)]
        for node in nodes:
            await complete_variants(http, url, headers, node, throttle=throttle, stats=stats)
        seen += len(nodes)
        if nodes:
            yield nodes
        info = products.get("pageInfo") or {}
        if not info.get("hasNextPage") or (limit and seen >= limit):
            return
        after = info.get("endCursor")


async def fetch_products(http: httpx.AsyncClient, host: str, cfg: ShopifyConnectorConfig,
                         limit: int) -> list[dict]:
    """Product nodes (active only unless ``include_drafts``), each with every variant."""
    return [n async for page in iter_pages(http, host, cfg, limit) for n in page]


async def complete_variants(http: httpx.AsyncClient, url: str, headers: dict, node: dict, *,
                            throttle: client.Throttle | None = None, stats: client.Stats | None = None) -> None:
    """Fetch the rest of a product's variants when the first page didn't hold them all."""
    variants = node.get("variants") or {}
    info = variants.get("pageInfo") or {}
    nodes = list(variants.get("nodes") or [])
    after = info.get("endCursor")
    while info.get("hasNextPage") and node.get("id") and after:
        data = await client.graphql(http, url, headers, VARIANTS_QUERY, {"id": node["id"], "after": after},
                                    throttle=throttle, stats=stats)
        page = ((data.get("product") or {}).get("variants")) or {}
        nodes.extend(page.get("nodes") or [])
        info = page.get("pageInfo") or {}
        after = info.get("endCursor")
    node["variants"] = {"nodes": nodes}
