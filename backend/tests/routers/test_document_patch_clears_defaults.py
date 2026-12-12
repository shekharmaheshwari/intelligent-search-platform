# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Saving a zero score / un-featured flag clears the Typesense field instead of storing 0/false."""
import pytest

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
    monkeypatch.setattr(indexes.ts, "update_document_fields", lambda col, did, f: out.append(f) or True)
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
