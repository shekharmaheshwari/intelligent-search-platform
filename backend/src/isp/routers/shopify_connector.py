# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Shopify connector endpoints: save the store settings, and import its products.

Rebuild needs nothing here — ``POST /indexes/{id}/rebuild`` accepts a Shopify
config like any other connector. The import itself runs through the shared
ingest task in ``routers/indexes.py`` (see services/infra/document_connectors.py).
"""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, HTTPException, status

from isp.models import IndexMeta, IngestStatus, ShopifyConnectorConfig
from isp.services.domain import index_service
from isp.services.infra import connector_secrets
from isp.services.infra.shopify import store_host
from isp.services.infra.shopify import sync as shopify_sync

router = APIRouter(prefix="/indexes", tags=["indexes"])


# Settings the connector form never sends; a save keeps the stored values unless the request sets them.
_KEPT_IF_OMITTED = ("static_fields",)


async def _checked(cfg: ShopifyConnectorConfig, saved: dict | None) -> dict:
    """
    Validated config to store: saved settings the request left out are kept, and
    the access token is resolved (null = keep saved) and encrypted.
    """
    try:
        store_host(cfg.store_url)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    new_cfg = {"type": "shopify", **cfg.model_dump()}
    for key in _KEPT_IF_OMITTED:
        if key not in cfg.model_fields_set and saved and key in saved:
            new_cfg[key] = saved[key]
    return await connector_secrets.prepare(new_cfg, saved)


def _saved_shopify(meta) -> dict | None:
    return next((c for c in meta.connectors if c.get("type") == "shopify"), None)


@router.post("/{idx_id}/connectors/shopify", response_model=IndexMeta, summary="Save a Shopify connector config")
async def save_shopify_connector(idx_id: str, cfg: ShopifyConnectorConfig):
    """Save the store settings without importing (replaces any saved Shopify connector)."""
    from isp.routers.indexes import _resolve_index
    resolved = await _resolve_index(idx_id)
    meta = resolved and await index_service.get_index(resolved.id)
    if not meta:
        raise HTTPException(404, "Index not found")
    new_cfg = await _checked(cfg, _saved_shopify(meta))
    meta.connectors = [c for c in meta.connectors if c.get("type") != "shopify"] + [new_cfg]
    await index_service.update_index(meta)
    return meta


@router.post("/{idx_id}/ingest/shopify", response_model=IngestStatus, summary="Import products from a Shopify store")
async def ingest_shopify(idx_id: str, cfg: ShopifyConnectorConfig, bg: BackgroundTasks, full: bool = False):
    """
    Read the store's products, embed them and **append** them to the index.

    Without an access token the public ``/products.json`` is read; with one,
    the Admin API. Returns ``state=queued`` at once; poll ``/status``.

    ``full=true`` reads every product instead of only those changed since the
    last run, so products deleted in the store are removed too. Search keeps
    working while it runs (unlike ``/rebuild``).
    """
    from isp.routers.indexes import _resolve_index, _run_ingest
    meta = await _resolve_index(idx_id)
    if not meta:
        raise HTTPException(404, "Index not found")
    new_cfg = await _checked(cfg, _saved_shopify(meta))
    existing = await index_service.get_status(meta.id)
    if existing and existing.state in ("running", "queued"):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Ingest already in progress for this index")
    meta.connectors = [new_cfg]
    await index_service.update_index(meta)
    if full:
        await shopify_sync.clear(meta.id)
    bg.add_task(_run_ingest, meta.id, new_cfg)
    s = IngestStatus(index_id=idx_id, state="queued")
    await index_service.set_status(s)
    return s
