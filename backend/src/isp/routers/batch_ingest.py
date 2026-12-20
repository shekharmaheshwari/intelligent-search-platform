# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Batch-by-batch indexing shared by the streaming connectors (website crawl, Shopify).

One function does the per-batch work — extensions → static fields → ISP schema
→ chunk → embed → upsert — so every streaming source behaves the same, and
memory stays flat however large the source is:

* :func:`rebatch` regroups whatever pages a source yields into batches bounded
  by document count **and** approximate text size (a page of 250 products with
  long descriptions doesn't become one huge embedding request).
* :class:`BatchWriter` writes one batch to a target collection and keeps the
  ingest status counts (``indexed``, ``failed``).
* :func:`rebuild_into_replacement` runs a fill function against a fresh
  replacement collection and switches search to it only when the fill
  succeeded (services/infra/collection_swap.py).

Collection lifecycle (create, switch, rollback) and the run's status
transitions stay with the callers (``_run_ingest`` / ``_run_rebuild``).
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable

from isp.services.domain import chunking, index_service
from isp.services.infra import collection_swap
from isp.services.infra.extension_runner import apply_extensions

log = logging.getLogger(__name__)

MAX_DOCS = 500                 # documents per batch
MAX_BYTES = 4_000_000          # approximate text bytes per batch


def approx_bytes(doc: dict) -> int:
    """Cheap size estimate of a document: the length of its text values (one level of lists)."""
    n = 0
    for v in doc.values():
        if isinstance(v, str):
            n += len(v)
        elif isinstance(v, (list, tuple)):
            n += sum(len(x) if isinstance(x, str) else 8 for x in v)
        else:
            n += 8
    return n


async def rebatch(pages: AsyncIterator[list[dict]], *, max_docs: int = MAX_DOCS,
                  max_bytes: int = MAX_BYTES) -> AsyncIterator[list[dict]]:
    """
    Regroup ``pages`` into batches of at most ``max_docs`` documents and about
    ``max_bytes`` of text. A single document larger than ``max_bytes`` is a batch of its own.
    """
    batch: list[dict] = []
    size = 0
    async for page in pages:
        for doc in page:
            n = approx_bytes(doc)
            if batch and (len(batch) >= max_docs or size + n > max_bytes):
                yield batch
                batch, size = [], 0
            batch.append(doc)
            size += n
    if batch:
        yield batch


class BatchWriter:
    """
    Writes batches into ``target`` (an index id, or a staging id from
    ``collection_swap.begin``) and counts them on ``status``.

    ``replace_chunks`` (appends) restores a document's previous records if its
    new ones fail and removes leftovers of an older chunk layout; a rebuild
    writes into an empty collection and doesn't need it. ``mark_chunked`` records
    the chunk layout as applied after the first write (appends); a rebuild
    records it when it switches collections.
    """

    def __init__(self, idx_id: str, target: str, *, ext_records: list[dict], static_fields: dict | None,
                 plan: chunking.ChunkingConfig | None, model: str, status,
                 replace_chunks: bool, mark_chunked: bool) -> None:
        self.idx_id = idx_id
        self.target = target
        self.ext_records = ext_records
        self.static_fields = static_fields or {}
        self.plan = plan
        self.model = model
        self.status = status
        self.replace_chunks = replace_chunks
        self.mark_chunked = mark_chunked
        self.seen = 0              # source documents handed to write()
        self.batches = 0
        self._marked = False

    async def write(self, items: list[dict]) -> int:
        """Index one batch; returns how many source documents were written."""
        from isp.routers import indexes as ix     # helpers live in the indexes router
        self.seen += len(items)
        batch = await apply_extensions(items, self.ext_records) if self.ext_records else items
        if self.static_fields:                    # static values win over source and extension output
            batch = [{**d, **self.static_fields} for d in batch if isinstance(d, dict)]
        batch = ix._chunk(ix._ensure_isp_schema(batch), self.plan)
        if not batch:
            return 0
        await ix._embed_in_place(batch, self.model)
        parents = len(chunking.parent_ids(batch))
        # Sync Typesense SDK — off the event loop so the source keeps fetching.
        ok = await asyncio.to_thread(ix._upsert, self.target, batch, self.plan,
                                     replace_chunks=self.replace_chunks)
        self.batches += 1
        self.status.indexed += ok
        self.status.failed += parents - ok
        if self.mark_chunked and not self._marked:   # chunk records exist now: group them
            await ix._mark_chunked(self.idx_id, self.plan)
            self._marked = True
        await index_service.set_status(self.status)
        return ok

    async def write_bounded(self, items: list[dict]) -> None:
        """Write a list a source produced, split by :func:`rebatch` limits first."""
        async def one():
            yield items
        await self.write_all(one())

    async def write_all(self, pages: AsyncIterator[list[dict]], **limits) -> None:
        """Write every page of a source, regrouped by :func:`rebatch`."""
        async for batch in rebatch(pages, **limits):
            await self.write(batch)


async def rebuild_into_replacement(idx_id: str, meta, *, vec_dim: int | None,
                                   plan: chunking.ChunkingConfig | None, ext_records: list[dict],
                                   static_fields: dict | None, model: str, status,
                                   fill: Callable[[BatchWriter], Awaitable[None]],
                                   empty_message: str) -> None:
    """
    Rebuild without a gap: ``fill`` writes into a new collection while search
    keeps reading the old one; manual documents and field settings are put in
    place too, then search switches over. On any failure — including a single
    document Typesense rejected — the new collection is removed and the index
    is exactly as before.

    Raises:
        ValueError: ``fill`` wrote nothing (``empty_message``).
        RuntimeError: Some documents (or manual documents) could not be written.
    """
    from isp.routers import indexes as ix
    staging = await asyncio.to_thread(collection_swap.begin, idx_id, vec_dim)
    writer = BatchWriter(idx_id, staging, ext_records=ext_records, static_fields=static_fields, plan=plan,
                         model=model, status=status, replace_chunks=False, mark_chunked=False)
    try:
        await fill(writer)
        if not writer.seen:
            raise ValueError(empty_message)
        if not status.indexed:
            raise RuntimeError(f"None of the {writer.seen} documents could be indexed; see the API log")
        if status.failed:
            raise RuntimeError(f"{status.failed} of {status.failed + status.indexed} documents could not be "
                               "indexed, so the current index was kept; see the API log")
        status.indexed += await ix._restore_manual_docs(idx_id, plan, target=staging, strict=True)
        await asyncio.to_thread(ix._reapply_field_config, meta, staging)
    except BaseException:
        await asyncio.to_thread(collection_swap.discard, staging)
        raise
    await ix._clear_applied(idx_id, meta)
    await asyncio.to_thread(collection_swap.switch, idx_id, staging)
    await ix._mark_chunked(idx_id, plan)
