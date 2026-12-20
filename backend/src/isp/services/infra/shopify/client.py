# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""HTTP for the Shopify connector: client, store host, retries and GraphQL calls."""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

MAX_RETRIES = 5
TIMEOUT = 30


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


def new_client() -> httpx.AsyncClient:
    """The HTTP client one fetch uses (tests replace this)."""
    return httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True,
                             headers={"User-Agent": "ISP-Shopify-Connector/1.0", "Accept": "application/json"})


async def sleep(seconds: float) -> None:
    """Every wait in the connector goes through here (tests replace this)."""
    await asyncio.sleep(seconds)


@dataclass
class Stats:
    """Counters for one import, shown in the ingest status."""
    requests: int = 0
    retries: int = 0


class Throttle:
    """
    The Admin API cost budget of one store, shared by every import in this
    process (a refresh and a rebuild of two indexes on the same store draw from
    the same bucket). Updated from ``extensions.cost.throttleStatus`` after each
    call; before a call it waits until the bucket has refilled enough for the
    expected cost, so imports slow down instead of hitting THROTTLED.
    """

    def __init__(self) -> None:
        self.available: float | None = None       # unknown until the first response
        self.maximum: float = 1000.0
        self.restore: float = 50.0                # points per second
        self.cost: float = 100.0                  # last query's actual cost
        self.at = time.monotonic()
        self.lock = asyncio.Lock()

    def _now_available(self) -> float:
        assert self.available is not None
        return min(self.maximum, self.available + (time.monotonic() - self.at) * self.restore)

    async def acquire(self) -> None:
        """Wait (if needed) for the expected cost, then reserve it."""
        async with self.lock:
            if self.available is None:
                return
            avail = self._now_available()
            if avail < self.cost and self.restore > 0:
                await sleep((self.cost - avail) / self.restore)
                avail = self.cost
            self.available, self.at = max(avail - self.cost, 0.0), time.monotonic()

    def update(self, body: dict) -> None:
        """Record the budget Shopify reported in a GraphQL response body."""
        cost = (body.get("extensions") or {}).get("cost") or {}
        status = cost.get("throttleStatus") or {}
        try:
            if "currentlyAvailable" in status:
                self.available = float(status["currentlyAvailable"])
                self.maximum = float(status.get("maximumAvailable") or self.maximum)
                self.restore = float(status.get("restoreRate") or self.restore)
                self.at = time.monotonic()
            if cost.get("actualQueryCost") or cost.get("requestedQueryCost"):
                self.cost = float(cost.get("actualQueryCost") or cost.get("requestedQueryCost"))
        except (TypeError, ValueError):
            pass


_throttles: dict[str, Throttle] = {}


def throttle_for(host: str) -> Throttle:
    """The shared cost budget for ``host``."""
    return _throttles.setdefault(host, Throttle())


async def send(http: httpx.AsyncClient, method: str, url: str, *, stats: Stats | None = None,
               **kw) -> httpx.Response:
    """Request with backoff on 429 / 5xx (Retry-After honoured)."""
    for attempt in range(MAX_RETRIES + 1):
        if stats:
            stats.requests += 1
            stats.retries += attempt > 0
        r = await http.request(method, url, **kw)
        if (r.status_code == 429 or r.status_code >= 500) and attempt < MAX_RETRIES:
            try:
                wait = float(r.headers.get("retry-after", ""))
            except ValueError:
                wait = 2.0 * (attempt + 1)
            await sleep(min(wait, 30.0))
            continue
        return r
    return r


def is_throttled(errors: list) -> bool:
    """True when a GraphQL error list says Shopify throttled the query."""
    return any((e.get("extensions") or {}).get("code") == "THROTTLED" for e in errors)


async def graphql(http: httpx.AsyncClient, url: str, headers: dict, query: str, variables: dict, *,
                  throttle: Throttle | None = None, stats: Stats | None = None) -> dict:
    """One Admin API call, retried while Shopify reports THROTTLED; returns ``data``."""
    body = await graphql_body(http, url, headers, query, variables, throttle=throttle, stats=stats)
    return body.get("data") or {}


async def graphql_body(http: httpx.AsyncClient, url: str, headers: dict, query: str, variables: dict, *,
                       throttle: Throttle | None = None, stats: Stats | None = None) -> dict:
    """
    One Admin API call; the whole response body. Waits for the shared cost
    budget first and retries while Shopify reports THROTTLED.

    Raises:
        ValueError: Token rejected, no Admin API at this host, or a GraphQL error.
    """
    for attempt in range(MAX_RETRIES + 1):
        if throttle:
            await throttle.acquire()
        r = await send(http, "POST", url, stats=stats, headers=headers,
                       json={"query": query, "variables": variables})
        if r.status_code in (401, 403):
            raise ValueError(f"Shopify rejected the access token (HTTP {r.status_code}). "
                             "It needs the read_products scope.")
        if r.status_code == 404:
            raise ValueError(f"No Shopify Admin API at {urlsplit(url).hostname} — "
                             "use the store's myshopify.com address.")
        r.raise_for_status()
        body = r.json()
        if throttle:
            throttle.update(body)
        errors = body.get("errors") or []
        if not errors:
            return body
        if not is_throttled(errors) or attempt == MAX_RETRIES:
            raise ValueError(f"Shopify API error: {errors[0].get('message', errors[0])}")
        if stats:
            stats.retries += 1
        await sleep(2.0 * (attempt + 1))
    return {}
