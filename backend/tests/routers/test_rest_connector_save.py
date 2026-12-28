# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""POST /indexes/{id}/connectors/rest edits the saved REST connector in place."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from isp.models import IndexMeta
from isp.routers import indexes as idx_router
from isp.services.infra.connector_merge import merge_saved

SAVED = {"type": "rest", "url": "https://old.test/api", "method": "GET", "headers": {},
         "auth": {"type": "api_key", "key_name": "X-Key", "key_value": "k1", "key_in": "header"},
         "field_map": {"name": "title"}, "static_fields": {"category": "phones"}, "result_path": "items"}


def _client(monkeypatch, connectors: list):
    meta = IndexMeta(id="abc123", name="Phones", description="", created_at="2026-12-27T00:00:00Z",
                     connectors=connectors)
    saved: list = []

    async def resolve(_id):
        return meta

    async def get_index(_id):
        return meta

    async def update(m):
        saved.append([dict(c) for c in m.connectors])

    monkeypatch.setattr(idx_router, "_resolve_index", resolve)
    monkeypatch.setattr(idx_router.index_service, "get_index", get_index)
    monkeypatch.setattr(idx_router.index_service, "update_index", update)
    app = FastAPI()
    app.include_router(idx_router.router, prefix="/v1")
    return TestClient(app), saved


def test_save_replaces_the_rest_connector_and_keeps_mapping_and_auth(monkeypatch):
    client, saved = _client(monkeypatch, [dict(SAVED)])
    r = client.post("/v1/indexes/abc123/connectors/rest",
                    json={"url": "https://new.test/api", "method": "POST", "body": "{}", "result_path": "data.items"})
    assert r.status_code == 200
    (stored,) = saved[-1]                                   # still one connector, not two
    assert stored["url"] == "https://new.test/api" and stored["method"] == "POST"
    assert stored["result_path"] == "data.items"
    assert stored["auth"]["key_value"] == "k1"              # not sent → kept
    assert stored["field_map"] == {"name": "title"}         # Mapping tab settings kept
    assert stored["static_fields"] == {"category": "phones"}


def test_save_with_new_auth_replaces_it(monkeypatch):
    client, saved = _client(monkeypatch, [dict(SAVED)])
    client.post("/v1/indexes/abc123/connectors/rest",
                json={"url": "https://old.test/api", "auth": {"type": "none"}})
    assert saved[-1][0]["auth"]["type"] == "none"


def test_first_rest_connector_goes_first(monkeypatch):
    client, saved = _client(monkeypatch, [{"type": "external", "url": "https://shop.test/p/"}])
    client.post("/v1/indexes/abc123/connectors/rest", json={"url": "https://api.test/x"})
    assert [c["type"] for c in saved[-1]] == ["rest", "external"]


def test_merge_saved_keeps_fields_forms_never_send():
    merged = merge_saved({"type": "sitemap", "max_workers": 8, "value_map": {"a": {"1": "one"}}},
                         {"type": "sitemap", "url": "https://x.test", "max_workers": 4, "value_map": {}})
    assert merged["max_workers"] == 8 and merged["value_map"] == {"a": {"1": "one"}}
    assert merge_saved(None, {"type": "rest", "auth": None}) == {"type": "rest", "auth": None}
