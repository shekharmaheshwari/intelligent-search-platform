# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
AWS S3 connector endpoints: save the bucket settings, and import its objects.

Rebuild needs nothing here — ``POST /indexes/{id}/rebuild`` accepts an S3
config like any other connector (its per-run credentials are split off there
too). The import runs through the shared ingest task in ``routers/indexes.py``.

Credentials sent with a request are used for that run only and **never
saved**; without them boto3's default chain is used (IAM role, or
``AWS_ACCESS_KEY_ID`` / ``AWS_SECRET_ACCESS_KEY`` in the backend environment).
Either way the identity needs ``s3:ListBucket`` on the bucket and
``s3:GetObject`` on the prefix.
"""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, HTTPException, status

from isp.models import IndexMeta, IngestStatus, S3ConnectorConfig
from isp.routers.s3_ingest import pop_credentials
from isp.services.domain import index_service

router = APIRouter(prefix="/indexes", tags=["indexes"])

# Settings the connector form never sends; a save keeps the stored values unless the request sets them.
_KEPT_IF_OMITTED = ("static_fields",)


def _to_store(cfg: S3ConnectorConfig, saved: dict | None) -> tuple[dict, dict[str, str]]:
    """Config to store (credentials removed, omitted settings kept) and the run's credentials."""
    new_cfg = {"type": "s3", **cfg.model_dump()}
    credentials = pop_credentials(new_cfg)
    for key in _KEPT_IF_OMITTED:
        if key not in cfg.model_fields_set and saved and key in saved:
            new_cfg[key] = saved[key]
    return new_cfg, credentials


def _saved_s3(meta) -> dict | None:
    return next((c for c in meta.connectors if c.get("type") == "s3"), None)


@router.post("/{idx_id}/connectors/s3", response_model=IndexMeta, summary="Save an AWS S3 connector config")
async def save_s3_connector(idx_id: str, cfg: S3ConnectorConfig):
    """Save the bucket settings without importing. Credentials in the body are discarded."""
    from isp.routers.indexes import _resolve_index
    resolved = await _resolve_index(idx_id)
    meta = resolved and await index_service.get_index(resolved.id)
    if not meta:
        raise HTTPException(404, "Index not found")
    new_cfg, _ = _to_store(cfg, _saved_s3(meta))
    meta.connectors = [c for c in meta.connectors if c.get("type") != "s3"] + [new_cfg]
    await index_service.update_index(meta)
    return meta


@router.post("/{idx_id}/ingest/s3", response_model=IngestStatus, summary="Ingest from an AWS S3 bucket")
async def ingest_s3(idx_id: str, cfg: S3ConnectorConfig, bg: BackgroundTasks):
    """
    Read every supported object under the bucket/prefix, embed it and **append**
    it to the index. Returns ``state=queued`` at once; poll ``/status``.
    """
    from isp.routers.indexes import _resolve_index, _run_ingest
    meta = await _resolve_index(idx_id)
    if not meta:
        raise HTTPException(404, "Index not found")
    existing = await index_service.get_status(meta.id)
    if existing and existing.state in ("running", "queued"):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Ingest already in progress for this index")
    new_cfg, credentials = _to_store(cfg, _saved_s3(meta))
    meta.connectors = [new_cfg]
    await index_service.update_index(meta)
    bg.add_task(_run_ingest, meta.id, new_cfg, credentials)
    s = IngestStatus(index_id=idx_id, state="queued")
    await index_service.set_status(s)
    return s
