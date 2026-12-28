# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""DELETE /indexes/{id}?discard=true removes an unfinished index without touching shared data."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from isp.models import IndexMeta
from isp.routers import indexes as idx_router


def _client(monkeypatch, **meta_fields):
    meta = IndexMeta(id="abc123", name="Phones", description="", created_at="2026-12-27T00:00:00Z", **meta_fields)
    calls: dict = {"deleted": [], "dropped": [], "purged": []}

    async def resolve(_id):
        return meta

    async def delete(idx_id, record_split=True):
        calls["deleted"].append((idx_id, record_split))
        return True

    monkeypatch.setattr(idx_router, "_resolve_index", resolve)
    monkeypatch.setattr(idx_router.index_service, "delete_index", delete)
    monkeypatch.setattr(idx_router.ts, "drop_collection", lambda i: calls["dropped"].append(i))
    monkeypatch.setattr(idx_router.ts, "delete_from_collection", lambda c, f: calls["purged"].append((c, f)))
    app = FastAPI()
    app.include_router(idx_router.router, prefix="/v1")
    return TestClient(app), calls


def test_discard_external_index_keeps_catalogue_documents(monkeypatch):
    client, calls = _client(monkeypatch, external_collection="catalog", external_filter="category:=phones")
    assert client.delete("/v1/indexes/abc123?discard=true").status_code == 204
    assert calls == {"deleted": [("abc123", False)], "dropped": [], "purged": []}


def test_discard_managed_index_drops_only_its_own_collection(monkeypatch):
    client, calls = _client(monkeypatch)
    assert client.delete("/v1/indexes/abc123?discard=true").status_code == 204
    assert calls == {"deleted": [("abc123", False)], "dropped": ["abc123"], "purged": []}


@pytest.mark.parametrize("external", [True, False])
def test_normal_delete_is_unchanged(monkeypatch, external):
    fields = {"external_collection": "catalog", "external_filter": "category:=phones"} if external else {}
    client, calls = _client(monkeypatch, **fields)
    assert client.delete("/v1/indexes/abc123").status_code == 204
    assert calls["deleted"] == [("abc123", True)]
    assert calls["purged"] == ([("catalog", "category:=phones")] if external else [])
