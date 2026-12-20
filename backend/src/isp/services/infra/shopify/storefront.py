# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""The public storefront catalogue: ``/products.json``, paged with ``?limit=250&page=N``."""
from __future__ import annotations

from collections.abc import AsyncIterator

import httpx

from isp.services.infra.shopify import client

PAGE_SIZE = 250                   # storefront /products.json maximum


async def iter_pages(http: httpx.AsyncClient, host: str, limit: int, *,
                     stats: client.Stats | None = None) -> AsyncIterator[list[dict]]:
    """Published products one page at a time; stops after the page that reaches ``limit`` (0 = all)."""
    page, seen = 1, 0
    while True:
        r = await client.send(http, "GET", f"https://{host}/products.json", stats=stats,
                              params={"limit": PAGE_SIZE, "page": page})
        if r.status_code in (401, 403, 404):
            raise ValueError(
                f"{host} does not share /products.json (HTTP {r.status_code}). "
                "Add an Admin API access token to read this store.")
        r.raise_for_status()
        try:
            batch = r.json().get("products") or []
        except ValueError as exc:
            raise ValueError(f"{host} did not return Shopify product JSON — is it a Shopify store?") from exc
        if limit:
            batch = batch[:max(limit - seen, 0)]
        seen += len(batch)
        if batch:
            yield batch
        if len(batch) < PAGE_SIZE or (limit and seen >= limit):
            return
        page += 1


async def fetch_products(http: httpx.AsyncClient, host: str, limit: int) -> list[dict]:
    """Published products as storefront JSON, at most ``limit`` (0 = all)."""
    return [p async for page in iter_pages(http, host, limit) for p in page]
