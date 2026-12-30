# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
AWS S3 ingest and rebuild: objects are listed, downloaded, parsed, embedded
and written batch by batch through the shared batch writer
(routers/batch_ingest.py), so memory stays flat however many objects match.

**Ingest** appends into the live collection. **Rebuild** writes into a
replacement collection and switches search to it only once every object has
been read (services/infra/collection_swap.py); a failed or empty read leaves
the current index untouched.

Per-run credentials (``access_key_id`` / ``secret_access_key`` /
``session_token``) are never part of the stored config: the endpoints strip
them with :func:`pop_credentials` and hand them to the job separately.
"""
from __future__ import annotations

import logging

from isp.models import S3ConnectorConfig, S3_CREDENTIAL_FIELDS
from isp.routers import batch_ingest
from isp.services.domain import chunking, extension_service, index_service
from isp.services.infra import embedding_service, s3_connector, typesense_client as ts
from isp.services.infra.agent.setup_executor import _flatten_objects

log = logging.getLogger(__name__)

TYPE = "s3"
EMPTY_MESSAGE = "0 documents read — check the bucket, prefix, file patterns and field mapping."
_BATCH = 500


def pop_credentials(cfg: dict) -> dict[str, str]:
    """
    Remove the request-only credential fields from an S3 connector dict (in
    place) and return them. Empty values are dropped, so the result is empty
    when the default credential chain should be used.
    """
    creds = {f: cfg.pop(f, "") for f in S3_CREDENTIAL_FIELDS}
    return {k: v for k, v in creds.items() if v}


def _config(connector_cfg: dict) -> S3ConnectorConfig:
    return S3ConnectorConfig(**{k: v for k, v in connector_cfg.items() if k != "type"})


def _source(cfg: S3ConnectorConfig, transform_exts: list[dict]):
    """
    Raw S3 records → what the batch writer expects. With transform extensions
    they get the raw records (every original field); otherwise the connector's
    id/title/content/url shortcuts are applied first.
    """
    def convert(raw: list[dict]) -> list[dict]:
        if transform_exts:
            return raw
        return [_flatten_objects(d) for d in s3_connector.to_docs(raw, cfg)]
    return convert


async def _read(cfg: S3ConnectorConfig, writer: batch_ingest.BatchWriter, transform_exts: list[dict], s,
                credentials: dict[str, str] | None, plan: chunking.ChunkingConfig | None) -> None:
    convert = _source(cfg, transform_exts)

    async def on_batch(raw: list[dict]) -> None:
        s.crawled += len(raw)        # the total is known only once the listing has ended
        docs = convert(raw)
        if docs:
            await writer.write_bounded(docs)
        else:
            await index_service.set_status(s)

    await s3_connector.fetch_batches(cfg, on_batch, batch_size=_BATCH, credentials=credentials or None,
                                     max_content_chars=plan.max_content_chars if plan else None)
    s.total = s.crawled


async def ingest(idx_id: str, connector_cfg: dict, ext_records: list[dict], s,
                 credentials: dict[str, str] | None = None) -> None:
    """Append from S3. Sets ``s.state = "done"`` on success."""
    from isp.routers.indexes import _chunking_plan
    ts.create_collection(idx_id)
    meta = await index_service.get_index(idx_id)
    plan = await _chunking_plan(meta, TYPE, rebuild=False)
    transform_exts = [e for e in ext_records if e.get("type", "transform") == "transform"]
    writer = batch_ingest.BatchWriter(
        idx_id, idx_id, ext_records=transform_exts, static_fields=connector_cfg.get("static_fields"),
        plan=plan, model=(meta.embed_model if meta else "") or embedding_service.get_current_model(),
        status=s, replace_chunks=True, mark_chunked=True)
    await _read(_config(connector_cfg), writer, transform_exts, s, credentials, plan)

    if writer.seen and not s.indexed:
        raise RuntimeError(f"None of the {writer.seen} S3 records could be indexed; see the API log")
    s.state = "done"
    # Re-read: settings saved while the run was going must survive.
    fresh = await index_service.get_index(idx_id)
    if fresh:
        fresh.doc_count = ts.count_documents(idx_id)
        await index_service.update_index(fresh)
    log.info("S3 ingest %s: %d records read, %d written, %d failed", idx_id, s.crawled, s.indexed, s.failed)


async def rebuild(idx_id: str, meta, cfg_dict: dict, s, plan: chunking.ChunkingConfig | None,
                  credentials: dict[str, str] | None = None) -> None:
    """Full rebuild into a replacement collection; the current index stays live until it's complete."""
    from isp.routers.indexes import _finish_rebuild, _rebuild_dim
    cfg = _config(cfg_dict)
    ext_records = await extension_service.list_index_extensions(idx_id)
    transform_exts = [e for e in ext_records if e.get("type", "transform") == "transform"]
    model = meta.embed_model or embedding_service.get_current_model()

    async def fill(writer: batch_ingest.BatchWriter) -> None:
        await _read(cfg, writer, transform_exts, s, credentials, plan)

    await batch_ingest.rebuild_into_replacement(
        idx_id, meta, vec_dim=await _rebuild_dim(model), plan=plan, ext_records=transform_exts,
        static_fields=cfg_dict.get("static_fields"), model=model, status=s, fill=fill,
        empty_message=EMPTY_MESSAGE)
    await _finish_rebuild(idx_id, meta, s)
