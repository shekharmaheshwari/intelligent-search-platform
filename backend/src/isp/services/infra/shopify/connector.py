# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Coordinates a Shopify import: picks storefront or Admin API, then maps products to documents.

:func:`iter_documents` yields documents one page at a time (what ingest and
rebuild use, so memory stays flat), and fills a :class:`Scan` with what the run
saw — the input for incremental refresh and deletion reconciliation
(services/infra/shopify/sync.py).
"""
from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime, timezone

import httpx

from isp.models import ShopifyConnectorConfig
from isp.services.infra import connector_secrets
from isp.services.infra.shopify import admin, client, storefront
from isp.services.infra.shopify.mapping import to_document

log = logging.getLogger(__name__)


@dataclass
class Scan:
    """What one run read from the store."""
    fetched: int = 0                                   # products read
    live_ids: set[str] = field(default_factory=set)    # products that belong in the index
    gone_ids: set[str] = field(default_factory=set)    # read, but must not be in the index
    skipped: int = 0                                   # unchanged since the watermark: not re-indexed
    complete: bool = False                             # reached the end of the catalogue
    stats: client.Stats = field(default_factory=client.Stats)
    mode: str = "storefront"


async def with_plain_token(cfg: ShopifyConnectorConfig) -> ShopifyConnectorConfig:
    """Copy of ``cfg`` with the saved (encrypted) access token decrypted; never stored."""
    token = await connector_secrets.reveal(cfg.access_token)
    return cfg.model_copy(update={"access_token": token or None})


async def _raw_pages(http: httpx.AsyncClient, host: str, cfg: ShopifyConnectorConfig, limit: int, *,
                     updated_since: str | None, stats: client.Stats) -> AsyncIterator[list[dict]]:
    if cfg.access_token:
        async for page in admin.iter_pages(http, host, cfg, limit, updated_since=updated_since, stats=stats):
            yield page
    else:
        async for page in storefront.iter_pages(http, host, limit, stats=stats):
            yield page


def _parse_time(value) -> datetime | None:
    """Timestamp from Shopify ("2026-12-19T10:00:00-05:00" or "…Z"); None when missing or unreadable."""
    try:
        t = datetime.fromisoformat(str(value).replace("Z", "+00:00")) if value else None
    except ValueError:
        return None
    return t if t is None or t.tzinfo else t.replace(tzinfo=timezone.utc)


def _keep(cfg: ShopifyConnectorConfig, raw: dict, doc: dict) -> bool:
    """False for products the settings exclude (sold out, or not active on the Admin API)."""
    status = str(raw.get("status") or "ACTIVE").upper()
    if raw.get("legacyResourceId") is not None and not cfg.include_drafts and status != "ACTIVE":
        return False
    return bool(cfg.include_unavailable or doc.get("available"))


async def iter_documents(cfg: ShopifyConnectorConfig, scan: Scan | None = None, *,
                         updated_since: str | None = None,
                         unchanged_before: str | None = None) -> AsyncIterator[list[dict]]:
    """
    ISP documents, one page at a time.

    ``updated_since`` (Admin API) asks Shopify for products changed since then
    only. ``unchanged_before`` (storefront, which can't filter) still reads every
    product but yields only those updated after it; the rest count as live but
    ``skipped``. Excluded products (sold out with ``include_unavailable`` off,
    or archived/draft) go to ``scan.gone_ids`` so an append can remove them.

    Raises:
        ValueError: Bad store URL, store unreachable, or token rejected.
    """
    scan = scan if scan is not None else Scan()
    cutoff = _parse_time(unchanged_before)
    host = client.store_host(cfg.store_url)
    limit = cfg.max_products or 0
    cfg = await with_plain_token(cfg)
    scan.mode = "admin" if cfg.access_token else "storefront"
    async with client.new_client() as http:
        try:
            async for page in _raw_pages(http, host, cfg, limit, updated_since=updated_since,
                                         stats=scan.stats):
                scan.fetched += len(page)
                docs: list[dict] = []
                for raw in page:
                    doc = to_document(raw, host) if isinstance(raw, dict) else None
                    if not doc:
                        continue
                    if not _keep(cfg, raw, doc):
                        scan.gone_ids.add(doc["id"])
                        continue
                    scan.live_ids.add(doc["id"])
                    if cutoff and (_parse_time(doc.get("updated_at")) or cutoff) < cutoff:
                        scan.skipped += 1
                        continue
                    docs.append(doc)
                if docs:
                    yield docs
        except httpx.HTTPError as exc:
            raise ValueError(f"Could not reach {host}: {exc}") from exc
    scan.complete = not limit or scan.fetched < limit
    log.info("Shopify %s: %d products read, %d to index, %d unchanged, %d excluded (%s, %d requests, %d retries)",
             host, scan.fetched, len(scan.live_ids) - scan.skipped, scan.skipped, len(scan.gone_ids),
             scan.mode, scan.stats.requests, scan.stats.retries)


async def fetch_raw_items(cfg: ShopifyConnectorConfig) -> list[dict]:
    """Products as Shopify returns them (storefront JSON or Admin API nodes)."""
    host = client.store_host(cfg.store_url)
    limit = cfg.max_products or 0
    cfg = await with_plain_token(cfg)
    async with client.new_client() as http:
        try:
            items = [p async for page in _raw_pages(http, host, cfg, limit, updated_since=None,
                                                    stats=client.Stats()) for p in page]
        except httpx.HTTPError as exc:
            raise ValueError(f"Could not reach {host}: {exc}") from exc
    return items[:limit] if limit else items


async def fetch_and_parse(cfg: ShopifyConnectorConfig) -> list[dict]:
    """
    ISP documents for the store's products (every page collected).

    Raises:
        ValueError: Bad store URL, store unreachable, or token rejected.
    """
    return [d async for page in iter_documents(cfg) for d in page]
