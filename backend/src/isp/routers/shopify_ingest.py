# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Shopify ingest and rebuild: products are fetched, embedded and written page by
page through the shared batch writer (routers/batch_ingest.py).

**Ingest** (the Import button and scheduled refreshes) is incremental once a
run has succeeded (services/infra/shopify/sync.py):

* Admin API: Shopify is asked only for products changed since the watermark.
* Storefront: ``/products.json`` can't filter, so every product is still read,
  but only changed ones are embedded and written.

Products the settings exclude (sold out with "Include sold-out" off, archived
or draft) are removed from the index when a run sees them. Products deleted
in Shopify are removed only after a **complete, unfiltered** scan (not limited
by Max products, not an Admin API change query): only then is "not seen"
proof that a product is gone.

**Rebuild** writes into a replacement collection and switches search to it
when every product is in (services/infra/collection_swap.py).
"""
from __future__ import annotations

import logging
from collections.abc import AsyncIterator

from isp.models import ShopifyConnectorConfig
from isp.routers import batch_ingest
from isp.services.domain import chunking, extension_service, index_service
from isp.services.infra import document_connectors, embedding_service, typesense_client as ts
from isp.services.infra.shopify import connector as shopify, sync

log = logging.getLogger(__name__)

TYPE = "shopify"
_DELETE_CHUNK = 100


def _config(connector_cfg: dict) -> ShopifyConnectorConfig:
    return ShopifyConnectorConfig(**{k: v for k, v in connector_cfg.items() if k != "type"})


async def _tracked(pages: AsyncIterator[list[dict]], scan: shopify.Scan, s) -> AsyncIterator[list[dict]]:
    """Pass pages through, keeping the fetched / retries counts on the status (saved with each batch)."""
    async for page in pages:
        s.crawled, s.retries = scan.fetched, scan.stats.retries
        yield page
    s.crawled, s.retries = scan.fetched, scan.stats.retries
    s.total = scan.fetched          # known only once the whole catalogue was read


def _doc_ids(ids: set[str]) -> list[str]:
    """Typesense ids for Shopify product ids (as _ensure_isp_schema writes them)."""
    from isp.routers.indexes import _resolve_doc_id
    return sorted({_resolve_doc_id(i, i) for i in ids})


def _delete_families(target: str, ids: list[str]) -> int:
    removed = 0
    for i in range(0, len(ids), _DELETE_CHUNK):
        removed += ts.delete_by_filter(target, chunking.family_filter(ids[i:i + _DELETE_CHUNK])) or 0
    return removed


def _reconcile(idx_id: str, scan: shopify.Scan) -> int:
    """Remove Shopify documents whose product wasn't in a complete scan; returns records removed."""
    live = set(_doc_ids(scan.live_ids))
    indexed = ts.export_documents(idx_id, ["id", chunking.GROUP_FIELD], f"source_type:={TYPE}")
    stale = sorted({chunking.parent_key(d) for d in indexed} - live)
    if stale:
        log.info("Shopify reconcile: removing %d products no longer in the store: index_id=%s", len(stale), idx_id)
    return _delete_families(idx_id, stale)


def _can_reconcile(cfg: ShopifyConnectorConfig, scan: shopify.Scan, admin_since: str | None) -> bool:
    return scan.complete and not cfg.max_products and admin_since is None and bool(scan.live_ids)


async def ingest(idx_id: str, connector_cfg: dict, ext_records: list[dict], s) -> None:
    """Append / refresh a Shopify index. Sets ``s.state = "done"`` on success."""
    ts.create_collection(idx_id)
    from isp.routers.indexes import _chunking_plan
    meta = await index_service.get_index(idx_id)
    plan = await _chunking_plan(meta, TYPE, rebuild=False)
    cfg = _config(connector_cfg)
    started = sync.now_iso()
    fp = sync.fingerprint(connector_cfg, ext_records, plan)
    since = sync.changed_since(await sync.load(idx_id), fp) if meta and meta.doc_count else None
    admin = bool(cfg.access_token)
    admin_since = since if admin else None

    scan = shopify.Scan()
    writer = batch_ingest.BatchWriter(
        idx_id, idx_id, ext_records=ext_records, static_fields=connector_cfg.get("static_fields"), plan=plan,
        model=(meta.embed_model if meta else "") or embedding_service.get_current_model(),
        status=s, replace_chunks=True, mark_chunked=True)
    pages = shopify.iter_documents(cfg, scan, updated_since=admin_since,
                                   unchanged_before=None if admin else since)
    await writer.write_all(_tracked(pages, scan, s))

    if writer.seen and not s.indexed:
        raise RuntimeError(f"None of the {writer.seen} products could be indexed; see the API log")
    # Excluded products seen in this run (sold out / archived): take them out of the index.
    gone = _doc_ids(scan.gone_ids - scan.live_ids)
    if gone:
        _delete_families(idx_id, gone)
    if _can_reconcile(cfg, scan, admin_since):
        _reconcile(idx_id, scan)
    elif not scan.complete or cfg.max_products:
        log.info("Shopify ingest: deletions not reconciled (partial scan): index_id=%s", idx_id)

    if cfg.max_products:
        await sync.clear(idx_id)            # a limited run never vouches for the rest of the catalogue
    elif s.failed:
        # Keep the previous watermark: the next run re-reads (and retries) every
        # product since then, including the ones that failed now.
        log.warning("Shopify ingest: %d products failed; watermark not advanced: index_id=%s", s.failed, idx_id)
    else:
        await sync.save(idx_id, started, fp)
    s.state = "done"
    fresh = await index_service.get_index(idx_id)
    if fresh:
        fresh.doc_count = ts.count_documents(idx_id)
        await index_service.update_index(fresh)
    log.info("Shopify ingest %s: %s, %d fetched, %d written, %d unchanged, %d removed as excluded",
             idx_id, "incremental" if since else "full", scan.fetched, s.indexed, scan.skipped, len(gone))


async def rebuild(idx_id: str, meta, cfg_dict: dict, s, plan: chunking.ChunkingConfig | None) -> None:
    """Full rebuild into a replacement collection; the current index stays live until it's complete."""
    from isp.routers.indexes import _finish_rebuild, _rebuild_dim
    cfg = _config(cfg_dict)
    ext_records = await extension_service.list_index_extensions(idx_id)
    model = meta.embed_model or embedding_service.get_current_model()
    started = sync.now_iso()
    scan = shopify.Scan()

    async def fill(writer: batch_ingest.BatchWriter) -> None:
        await writer.write_all(_tracked(shopify.iter_documents(cfg, scan), scan, s))

    await batch_ingest.rebuild_into_replacement(
        idx_id, meta, vec_dim=await _rebuild_dim(model), plan=plan, ext_records=ext_records,
        static_fields=cfg_dict.get("static_fields"), model=model, status=s, fill=fill,
        empty_message=document_connectors.EMPTY_MESSAGE[TYPE])
    await _finish_rebuild(idx_id, meta, s)
    if cfg.max_products:
        await sync.clear(idx_id)
    else:
        await sync.save(idx_id, started, sync.fingerprint(cfg_dict, ext_records, plan))
