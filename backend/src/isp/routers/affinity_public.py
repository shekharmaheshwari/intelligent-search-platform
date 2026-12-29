# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Personalisation dimensions for storefronts, without a login.

A shopper's page records each product view under the keys its index
personalises on, so it needs those keys and tier thresholds. Only what that
takes is returned: enabled dimensions, and never boosts, labels or other
index settings.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from isp.routers.indexes import _resolve_index

router = APIRouter(prefix="/indexes", tags=["public"])

_PUBLIC_KEYS = ("field", "action_key", "derived_from", "thresholds")


def public_dimensions(dims: list[dict] | None) -> list[dict]:
    """The enabled dimensions, each cut down to what recording a view needs."""
    return [
        {k: d[k] for k in _PUBLIC_KEYS if d.get(k) is not None}
        for d in dims or []
        if isinstance(d, dict) and d.get("field") and d.get("enabled", True) is not False
    ]


@router.get("/{idx_id}/affinity-dimensions/public",
            summary="Personalisation keys a storefront records views under (no auth)")
async def get_public_affinity_dimensions(idx_id: str) -> dict:
    meta = await _resolve_index(idx_id)
    if not meta:
        raise HTTPException(404, "Index not found")
    return {"dimensions": public_dimensions(meta.affinity_dimensions)}
