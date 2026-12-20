# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Incremental refresh state for a Shopify index: a failure-safe watermark.

* The watermark is the **start** time of the last successful run, saved only
  after that run finished — a failed run leaves it where it was, so the next
  run re-reads everything the failed one may have missed.
* The next run reads products changed since ``watermark - OVERLAP`` (clock skew
  and products saved while the last run was reading). Re-reading a product is
  harmless: documents are upserted under the product's stable id.
* The watermark belongs to one set of settings (:func:`fingerprint`): a changed
  store, token mode, filter, static field, extension or chunking config makes
  the next run a full one.

Kept in ``app_settings`` as ``shopify_sync:{index_id}``.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone

from isp.services.domain import settings_service

OVERLAP = timedelta(minutes=10)
_KEY = "shopify_sync:{}"


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def fingerprint(connector_cfg: dict, ext_records: list[dict], plan: object | None) -> str:
    """Settings that change what a product's document looks like (the token itself is left out)."""
    cfg = {k: v for k, v in connector_cfg.items() if k != "access_token"}
    cfg["mode"] = "admin" if connector_cfg.get("access_token") else "storefront"
    plan_dump = plan.model_dump() if hasattr(plan, "model_dump") else plan
    blob = json.dumps({"cfg": cfg, "ext": ext_records, "plan": plan_dump}, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


async def load(idx_id: str) -> dict | None:
    raw = await settings_service.get_setting(_KEY.format(idx_id))
    try:
        return json.loads(raw) if raw else None
    except ValueError:
        return None


async def save(idx_id: str, started: str, fp: str) -> None:
    """Record a successful run that started at ``started``."""
    await settings_service.set_setting(_KEY.format(idx_id), json.dumps({"watermark": started, "fingerprint": fp}))


async def clear(idx_id: str) -> None:
    """Forget the watermark: the next run reads everything."""
    await settings_service.set_setting(_KEY.format(idx_id), "")


def changed_since(state: dict | None, fp: str) -> str | None:
    """
    ISO time to read changes from (watermark minus the overlap), or None for a
    full run: no successful run yet, or the settings changed since.
    """
    if not state or state.get("fingerprint") != fp or not state.get("watermark"):
        return None
    try:
        mark = datetime.fromisoformat(str(state["watermark"]).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (mark - OVERLAP).replace(microsecond=0).isoformat().replace("+00:00", "Z")
