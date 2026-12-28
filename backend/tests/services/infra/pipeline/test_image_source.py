# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Image search on one pipeline source."""
import asyncio

from isp.models import IndexMeta
from isp.services.domain.pipeline.models import SourceQuery
from isp.services.infra import image_embedding
from isp.services.infra.pipeline import image_source

READY = {"enabled": True, "last_run": {"state": "done", "model": "m"}}


def _meta(cfg):
    return IndexMeta(id="idx", name="n", description="", created_at="x", image_search=cfg)


def _model(monkeypatch, model="m"):
    monkeypatch.setattr(image_embedding, "get_image_model", lambda: model)
    monkeypatch.setattr(image_embedding, "model_available", lambda m: True)


def test_source_without_indexed_images_is_skipped(monkeypatch):
    _model(monkeypatch)
    called = []
    monkeypatch.setattr(image_source.ts, "search_by_image_vec", lambda *a, **k: called.append(a))
    r = asyncio.run(image_source.search_images(
        _meta({"enabled": True, "last_run": {"state": "done", "model": "old"}}), "idx",
        SourceQuery(q="", image_vector=(0.1,))))
    assert r.skipped and r.ok and called == []


def test_ready_source_searches_with_vector_page_and_filter(monkeypatch):
    _model(monkeypatch)
    monkeypatch.setattr(image_source, "image_filter", lambda idx, f: "brand:=[`A`]" if f else None)
    calls = []

    def search(index_id, vec, page, per_page, filter_by=None):
        calls.append((index_id, vec, page, per_page, filter_by))
        return {"hits": [{"document": {"id": "d"}, "vector_distance": 0.2}], "found": 9}

    monkeypatch.setattr(image_source.ts, "search_by_image_vec", search)
    r = asyncio.run(image_source.search_images(_meta(READY), "idx", SourceQuery(
        q="", page=2, per_page=5, filters={"brand": ["A"]}, image_vector=(0.1, 0.2))))
    assert calls == [("idx", [0.1, 0.2], 2, 5, "brand:=[`A`]")]
    assert (r.found, r.hits[0]["vector_distance"]) == (9, 0.2)
