# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Product details page (PDP) API.

Admin (login):
    GET  /v1/indexes/{id}/pdp-config   saved config, plus a row for every field the documents have
    PUT  /v1/indexes/{id}/pdp-config   save it

Public (no login, rate limited per IP):
    GET  /v1/indexes/{id}/products/{doc_id}   one product, with only the enabled fields

Fields that are off never leave the server, and embeddings never do.
"""
from __future__ import annotations

import logging
import time

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from isp.models import IndexMeta
from isp.routers.indexes import _resolve_index
from isp.services.domain import pdp_config, pdp_service
from isp.services.infra import embedding_service

log = logging.getLogger(__name__)

router = APIRouter(prefix="/indexes", tags=["pdp"])

PUBLIC_RATE_LIMIT = 240      # product views per minute per IP


class PdpField(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    label: str = Field(default="", max_length=120)
    enabled: bool = False


class PdpConfigUpdate(BaseModel):
    enabled: bool = False
    fields: list[PdpField] = Field(default_factory=list, max_length=500)


async def _index_or_404(idx_id: str) -> IndexMeta:
    meta = await _resolve_index(idx_id)
    if not meta:
        raise HTTPException(404, "Index not found")
    return meta


async def _rate_limited(request: Request) -> bool:
    """True past ``PUBLIC_RATE_LIMIT`` requests this minute from one IP (never blocks without Redis)."""
    ip = request.headers.get("x-real-ip") or (request.client.host if request.client else "unknown")
    try:
        redis = await embedding_service._get_redis()
        if redis is None:
            return False
        key = f"isp:pdp:{ip}:{int(time.time() // 60)}"
        n = await redis.incr(key)
        if n == 1:
            await redis.expire(key, 70)
        return n > PUBLIC_RATE_LIMIT
    except Exception:
        return False


async def _state(meta: IndexMeta) -> dict:
    saved = pdp_config.normalise(meta.pdp_config)
    docs = await pdp_service.sample_documents(meta)
    return {
        "enabled": saved["enabled"],
        "fields": pdp_config.merge_with_discovered(saved, pdp_config.discover_fields(docs)),
        "sample_id": str(docs[0].get("id", "")) if docs else "",
    }


@router.get("/{idx_id}/pdp-config", summary="Product page API settings and the fields documents have")
async def get_pdp_config(idx_id: str) -> dict:
    return await _state(await _index_or_404(idx_id))


@router.put("/{idx_id}/pdp-config", summary="Save product page API settings")
async def put_pdp_config(idx_id: str, body: PdpConfigUpdate) -> dict:
    meta = await _index_or_404(idx_id)
    await pdp_service.save_config(meta, body.model_dump())
    return await _state(meta)


@router.get("/{idx_id}/products/{doc_id:path}", tags=["public"],
            summary="One product for a product details page (no auth)")
async def get_public_product(idx_id: str, doc_id: str, request: Request) -> dict:
    if await _rate_limited(request):
        raise HTTPException(429, "Too many requests, try again in a minute")
    meta = await _resolve_index(idx_id)
    # Same answer for an unknown index, PDP off and an unknown product: nothing leaks.
    if not meta or not pdp_config.normalise(meta.pdp_config)["enabled"]:
        raise HTTPException(404, "Product not found")
    try:
        doc = await pdp_service.get_document(meta, doc_id)
    except Exception:
        log.exception("pdp: product lookup failed: index=%s", meta.id)
        raise HTTPException(503, "Product lookup failed, try again")
    if not doc:
        raise HTTPException(404, "Product not found")
    return {
        "index_id": meta.id,
        "product": pdp_config.trim(doc, meta.pdp_config),
        "labels": pdp_config.labels(meta.pdp_config),
    }
