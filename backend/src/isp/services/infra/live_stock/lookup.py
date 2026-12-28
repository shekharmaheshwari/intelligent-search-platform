# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Ask the store's real API for one item's stock and price.

Answers are cached for ``cache_s`` seconds per item, so quick repeat clicks make
one call. Any failure (timeout, HTTP error, unreadable answer) raises
:class:`LiveStockUnavailable`; the caller decides what to do from ``on_error``.
"""
from __future__ import annotations

import json
import time
from collections import OrderedDict
from typing import Any, Callable
from urllib.parse import quote

import httpx

from isp.models.live_stock import LiveStockConfig, LiveStockResult
from isp.services.domain.pipeline.mapping import resolve_path
from isp.services.infra import rest_auth
from isp.services.infra.shopify.client import store_host


class LiveStockUnavailable(RuntimeError):
    """The live lookup failed; the message is safe to show to the store owner."""


# Recently checked items, oldest first. Bounded: expired entries are dropped and
# the oldest are evicted once MAX_CACHED is reached.
MAX_CACHED = 5000
_cache: "OrderedDict[tuple[str, str], tuple[float, LiveStockResult]]" = OrderedDict()


def clear_cache(index_id: str | None = None) -> None:
    for key in [k for k in _cache if index_id is None or k[0] == index_id]:
        _cache.pop(key, None)


def _cache_get(key: tuple[str, str]) -> LiveStockResult | None:
    hit = _cache.get(key)
    if hit is None:
        return None
    if hit[0] <= time.monotonic():
        del _cache[key]
        return None
    return hit[1]


def _cache_put(key: tuple[str, str], ttl_s: float, value: LiveStockResult) -> None:
    now = time.monotonic()
    _cache.pop(key, None)
    _cache[key] = (now + ttl_s, value)
    # Entries go in roughly expiry order, so expired ones sit at the front.
    while _cache and (len(_cache) > MAX_CACHED or next(iter(_cache.values()))[0] <= now):
        _cache.popitem(last=False)


def new_client(timeout_s: float) -> httpx.AsyncClient:
    """The HTTP client one lookup uses (tests replace this)."""
    return httpx.AsyncClient(timeout=timeout_s, follow_redirects=True)


# ── Reading values ───────────────────────────────────────────────────────────

_TRUE = {"true", "yes", "1", "in_stock", "instock", "available", "in stock"}
_FALSE = {"false", "no", "0", "out_of_stock", "outofstock", "unavailable", "sold_out", "out of stock"}


def to_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value > 0
    if isinstance(value, str):
        v = value.strip().lower()
        if v in _TRUE:
            return True
        if v in _FALSE:
            return False
    return None


def to_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return max(int(float(value)), 0)
    except (TypeError, ValueError):
        return None


def _read(data: Any, path: str) -> Any:
    return resolve_path(data, path) if path else None


def result_from(data: Any, cfg: LiveStockConfig, to_cents: Callable[[Any], int | None]) -> LiveStockResult:
    """Values from a REST answer, using the configured paths."""
    quantity = to_int(_read(data, cfg.quantity_path))
    available = to_bool(_read(data, cfg.available_path))
    if available is None and quantity is not None:
        available = quantity > 0
    price = to_cents(_read(data, cfg.price_path)) if cfg.price_path else None
    if available is None and price is None:
        raise LiveStockUnavailable("The answer has none of the configured fields — check the response paths")
    return LiveStockResult(available=available, quantity=quantity, price_cents=price,
                           currency=str(_read(data, cfg.currency_path) or "").upper()[:3], source="rest")


# ── Sources ──────────────────────────────────────────────────────────────────

async def _rest(cfg: LiveStockConfig, doc_id: str, to_cents) -> LiveStockResult:
    if not cfg.url.strip():
        raise LiveStockUnavailable("No inventory URL is set")
    url = cfg.url.replace("{id}", quote(doc_id, safe=""))
    body = cfg.body.replace("{id}", json.dumps(doc_id)[1:-1]) if cfg.body.strip() else None
    async with new_client(cfg.timeout_s) as http:
        try:
            auth_headers, params = await rest_auth.apply_auth(cfg.auth, http)
            res = await http.request(cfg.method, url, headers={**cfg.headers, **auth_headers},
                                     params=params or None, content=body)
        except rest_auth.AuthError as exc:
            raise LiveStockUnavailable(f"Authentication failed: {exc}") from None
        except httpx.TimeoutException:
            raise LiveStockUnavailable(f"No answer within {cfg.timeout_s:g}s") from None
        except httpx.HTTPError as exc:
            raise LiveStockUnavailable(f"Request failed: {type(exc).__name__}") from None
    if res.status_code == 404:
        return LiveStockResult(available=False, quantity=0, source="rest")
    if res.status_code >= 400:
        raise LiveStockUnavailable(f"The inventory API answered HTTP {res.status_code}")
    try:
        data = res.json()
    except ValueError:
        raise LiveStockUnavailable("The inventory API did not answer with JSON") from None
    return result_from(data, cfg, to_cents)


async def _shopify(cfg: LiveStockConfig, doc: dict, connectors: list[dict]) -> LiveStockResult:
    """The storefront's public ``/products/{handle}.js``: availability and price (in cents)."""
    shop = next((c for c in connectors if c.get("type") == "shopify"), None)
    if not shop:
        raise LiveStockUnavailable("This index has no Shopify connector")
    handle = str(doc.get("handle") or "")
    if not handle:
        raise LiveStockUnavailable("This item has no Shopify handle")
    try:
        host = store_host(str(shop.get("store_url") or ""))
    except ValueError as exc:
        raise LiveStockUnavailable(str(exc)) from None
    async with new_client(cfg.timeout_s) as http:
        try:
            res = await http.get(f"https://{host}/products/{quote(handle, safe='')}.js")
        except httpx.TimeoutException:
            raise LiveStockUnavailable(f"No answer within {cfg.timeout_s:g}s") from None
        except httpx.HTTPError as exc:
            raise LiveStockUnavailable(f"Request failed: {type(exc).__name__}") from None
    if res.status_code == 404:
        return LiveStockResult(available=False, quantity=0, source="shopify")
    if res.status_code >= 400:
        raise LiveStockUnavailable(f"The store answered HTTP {res.status_code}")
    try:
        data = res.json()
    except ValueError:
        raise LiveStockUnavailable("The store did not answer with JSON") from None
    variants = [v for v in data.get("variants") or [] if isinstance(v, dict)]
    in_stock = [v for v in variants if v.get("available")]
    prices = [to_int(v.get("price")) for v in (in_stock or variants)]
    prices = [p for p in prices if p is not None]
    return LiveStockResult(
        available=bool(data.get("available", bool(in_stock))),
        price_cents=min(prices) if prices else to_int(data.get("price")),
        currency=str(doc.get("currency") or "").upper()[:3],
        source="shopify",
    )


async def lookup(index_id: str, doc_id: str, doc: dict, cfg: LiveStockConfig,
                 connectors: list[dict], to_cents, *, use_cache: bool = True) -> LiveStockResult | None:
    """Live values for one item, or None when the index uses its own fields (``source: none``)."""
    if cfg.source == "none":
        return None
    key = (index_id, doc_id)
    if use_cache and (hit := _cache_get(key)) is not None:
        return hit
    started = time.monotonic()
    if cfg.source == "shopify":
        out = await _shopify(cfg, doc, connectors)
    else:
        out = await _rest(cfg, doc_id, to_cents)
    out.elapsed_ms = int((time.monotonic() - started) * 1000)
    if cfg.cache_s:
        _cache_put(key, cfg.cache_s, out)
    return out
