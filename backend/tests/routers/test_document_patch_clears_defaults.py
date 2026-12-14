# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Saving a zero score / un-featured flag clears the Typesense field instead of storing 0/false."""
import asyncio
import threading
import pytest
from fastapi import HTTPException

from isp.routers import indexes


class _Meta:
    id = "idx"


@pytest.fixture
def written(monkeypatch):
    out: list[dict] = []

    async def resolve(_):
        return _Meta()

    monkeypatch.setattr(indexes, "_resolve_index", resolve)
    monkeypatch.setattr(indexes.ts, "retrieve_document", lambda col, did: {"id": did, "metadata": "{}"})
    monkeypatch.setattr(indexes.ts, "update_documents", lambda idx_id, docs: out.extend(docs) or len(docs))
    monkeypatch.setattr(indexes.manual_docs, "is_manual_id", lambda _: False)
    return out


async def test_zero_and_false_clear_the_fields(written):
    await indexes.update_document("idx", "d1", indexes.DocPatchRequest(popularity=0, is_featured=False))
    assert written[0]["popularity"] is None
    assert written[0]["is_featured"] is None


async def test_set_values_are_stored(written):
    await indexes.update_document("idx", "d1", indexes.DocPatchRequest(popularity=7, is_featured=True))
    assert written[0]["popularity"] == 7
    assert written[0]["is_featured"] is True


async def test_omitted_fields_are_left_alone(written):
    await indexes.update_document("idx", "d1", indexes.DocPatchRequest(boost_queries_equal=["perfume"]))
    assert "popularity" not in written[0] and "is_featured" not in written[0]
    assert written[0]["boost_queries_equal"] == ["perfume"]


async def test_chunked_document_updates_all_chunks_in_single_batch(monkeypatch):
    batch_calls: list[tuple[str, list[dict]]] = []

    async def resolve(_):
        return _Meta()

    monkeypatch.setattr(indexes, "_resolve_index", resolve)
    monkeypatch.setattr(
        indexes.ts,
        "retrieve_document",
        lambda col, did: {"id": did, "parent_id": "p1", "chunk_count": 3, "metadata": "{}"},
    )
    monkeypatch.setattr(
        indexes.ts,
        "export_documents",
        lambda idx_id, fields, flt: [{"id": "c1"}, {"id": "c2"}, {"id": "c3"}],
    )
    monkeypatch.setattr(
        indexes.ts,
        "update_documents",
        lambda idx_id, docs: batch_calls.append((idx_id, docs)) or len(docs),
    )
    monkeypatch.setattr(indexes.manual_docs, "is_manual_id", lambda _: False)

    res = await indexes.update_document("idx", "c1", indexes.DocPatchRequest(popularity=5))
    assert res == {"ok": True}
    assert len(batch_calls) == 1
    assert batch_calls[0][0] == "idx"
    assert [d["id"] for d in batch_calls[0][1]] == ["c1", "c2", "c3"]
    assert all(d["popularity"] == 5 for d in batch_calls[0][1])


async def test_partial_batch_update_raises_500(monkeypatch):
    async def resolve(_):
        return _Meta()

    monkeypatch.setattr(indexes, "_resolve_index", resolve)
    monkeypatch.setattr(
        indexes.ts,
        "retrieve_document",
        lambda col, did: {"id": did, "parent_id": "p1", "chunk_count": 2, "metadata": "{}"},
    )
    monkeypatch.setattr(
        indexes.ts,
        "export_documents",
        lambda idx_id, fields, flt: [{"id": "c1"}, {"id": "c2"}],
    )
    monkeypatch.setattr(indexes.ts, "update_documents", lambda idx_id, docs: 1)

    with pytest.raises(HTTPException) as exc:
        await indexes.update_document("idx", "c1", indexes.DocPatchRequest(popularity=5))
    assert exc.value.status_code == 500


async def test_batch_update_exception_raises_500(monkeypatch):
    async def resolve(_):
        return _Meta()

    def boom(idx_id, docs):
        raise RuntimeError("typesense timeout")

    monkeypatch.setattr(indexes, "_resolve_index", resolve)
    monkeypatch.setattr(
        indexes.ts,
        "retrieve_document",
        lambda col, did: {"id": did, "metadata": "{}"},
    )
    monkeypatch.setattr(indexes.ts, "update_documents", boom)

    with pytest.raises(HTTPException) as exc:
        await indexes.update_document("idx", "d1", indexes.DocPatchRequest(popularity=5))
    assert exc.value.status_code == 500


async def test_blocking_typesense_calls_do_not_block_event_loop(monkeypatch):
    async def resolve(_):
        return _Meta()

    in_thread = threading.Event()
    proceed = threading.Event()

    def slow_retrieve(col, did):
        in_thread.set()
        proceed.wait(timeout=2)
        return {"id": did, "metadata": "{}"}

    monkeypatch.setattr(indexes, "_resolve_index", resolve)
    monkeypatch.setattr(indexes.ts, "retrieve_document", slow_retrieve)
    monkeypatch.setattr(indexes.ts, "update_documents", lambda idx_id, docs: len(docs))
    monkeypatch.setattr(indexes.manual_docs, "is_manual_id", lambda _: False)

    task = asyncio.create_task(
        indexes.update_document("idx", "d1", indexes.DocPatchRequest(popularity=3))
    )
    ticks = 0
    while not in_thread.is_set() and ticks < 100:
        await asyncio.sleep(0.005)
        ticks += 1
    assert in_thread.is_set()
    # Event loop stays responsive while retrieve_document blocks in worker thread.
    await asyncio.sleep(0.005)
    proceed.set()
    assert await task == {"ok": True}
