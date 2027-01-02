# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Suggestions are scoped per index (services/infra/suggestion_scope.py).

Two Shopify shops share the intent_label "product". One shop's phrases and
shoppers' searches must never show in the other, and seeding one must not
delete the other's suggestions.
"""
from __future__ import annotations

import pytest

from isp.routers import catalog
from isp.services.domain import suggestion_service
from isp.services.infra import suggestion_scope
from isp.services.infra import typesense_client as ts

SHOP_A, SHOP_B = "aaaaaaaaaaaa", "bbbbbbbbbbbb"


class _Conn:
    def __init__(self, row=None, rows=None):
        self.row, self.rows, self.sql = row, rows or [], None

    async def fetchrow(self, sql, *args):
        return self.row

    async def fetch(self, sql, *args):
        self.sql = sql
        return self.rows


def _pool(conn):
    class _Ctx:
        async def __aenter__(self):
            return conn

        async def __aexit__(self, *exc):
            return False

    class _Pool:
        def acquire(self):
            return _Ctx()

    async def get_pool():
        return _Pool()
    return get_pool


# ── Reads ─────────────────────────────────────────────────────────────────────

def _docs_by_filter(own, legacy):
    """Fake _suggestion_docs: the index filter returns `own`, anything else `legacy`."""
    calls = []

    def fake(q, limit, sort_by, filter_by):
        calls.append(filter_by)
        return own if filter_by and filter_by.startswith("index_id:=") else legacy
    return fake, calls


def test_scoped_read_returns_only_own_entries(monkeypatch):
    fake, calls = _docs_by_filter(own=[{"id": "1", "query": "winter snowboard", "index_id": SHOP_A}],
                                  legacy=[{"id": "2", "query": "b's phrase", "index_id": SHOP_B}])
    monkeypatch.setattr(ts, "_suggestion_docs", fake)

    out = ts.get_suggestions("win", "product", 8, index_id=SHOP_A)

    assert [s["text"] for s in out] == ["winter snowboard"]
    assert calls == [f"index_id:=`{SHOP_A}`"]


def test_scoped_read_never_serves_ownerless_or_foreign_entries(monkeypatch):
    # Ownerless entries (written before scoping) could belong to any index sharing
    # the label, so a scoped request does not fall back to them — even when the
    # index has no local match for this query.
    fake, calls = _docs_by_filter(own=[], legacy=[
        {"id": "old", "query": "legacy phrase"},
        {"id": "b", "query": "b's phrase", "index_id": SHOP_B},
    ])
    monkeypatch.setattr(ts, "_suggestion_docs", fake)

    assert ts.get_suggestions("phr", "product", 8, index_id=SHOP_A) == []
    assert calls == [f"index_id:=`{SHOP_A}`"]


def test_unscoped_read_is_unchanged(monkeypatch):
    fake, calls = _docs_by_filter(own=[], legacy=[{"id": "x", "query": "kiwi"}])
    monkeypatch.setattr(ts, "_suggestion_docs", fake)

    assert [s["text"] for s in ts.get_suggestions("ki", "fruit", 8)] == ["kiwi"]
    assert calls == ["category:=fruit || type:=query"]


def test_admin_listing_is_scoped(monkeypatch):
    seen = []

    def fake(category, q, page, per_page, filter_by):
        seen.append(filter_by)
        return {"hits": [{"id": "1", "index_id": SHOP_A}], "found": 1}
    monkeypatch.setattr(ts, "_list_suggestions", fake)

    assert ts.list_suggestions_by_category("product", "", 1, 20, index_id=SHOP_A)["found"] == 1
    assert seen == [f"index_id:=`{SHOP_A}`"]


def test_admin_listing_has_no_category_fallback(monkeypatch):
    seen = []

    def fake(category, q, page, per_page, filter_by):
        seen.append((category, filter_by))
        return {"hits": [], "found": 0}
    monkeypatch.setattr(ts, "_list_suggestions", fake)

    assert ts.list_suggestions_by_category("product", "", 1, 20, index_id=SHOP_A)["found"] == 0
    assert seen == [(None, f"index_id:=`{SHOP_A}`")]


def test_featured_pins_are_looked_up_in_the_index_only(monkeypatch):
    params = {}

    class _Docs:
        def search(self, p):
            params.update(p)
            return {"hits": [{"document": {"query": "gift card", "featured_doc_ids": ["7"]}}]}

    class _Client:
        collections = {"search_suggestions": type("C", (), {"documents": _Docs()})()}

    monkeypatch.setattr(ts, "get_client", lambda: _Client())

    assert ts.get_featured_doc_ids_for_query("Gift Card", SHOP_A) == ["7"]
    assert params["filter_by"] == f"index_id:=`{SHOP_A}`"


# ── Seeding ───────────────────────────────────────────────────────────────────

@pytest.fixture
def seed_env(monkeypatch):
    """Seed one index with every store call faked; records deletes and upserts."""
    env = {"deleted_catalog": [], "deleted_ids": [], "upserted": [], "legacy_boosts": {}, "boosts": {}}

    class _Docs:
        def search(self, params):
            return {"hits": [{"document": {"id": "p1", "title": "Winter Snowboard"}}]}

    class _Col:
        documents = _Docs()

    class _Client:
        collections = {ts.collection_name(SHOP_B): _Col()}

    async def no_ext(index_id):
        return [{"name": "shopify_suggestions", "code": "", "enabled": True}]

    monkeypatch.setattr(ts, "get_client", lambda: _Client())
    monkeypatch.setattr(suggestion_service, "get_pool", _pool(_Conn(row={"intent_label": "product"})))
    monkeypatch.setattr(suggestion_service.extension_service, "list_index_extensions", no_ext)
    monkeypatch.setattr(suggestion_service, "_run_extraction_sync",
                        lambda docs, ext: [("winter snowboard", "product", None, None)])
    monkeypatch.setattr(suggestion_scope, "catalog_boost_map", lambda i: dict(env["boosts"]))
    monkeypatch.setattr(suggestion_scope, "delete_catalog", lambda i: env["deleted_catalog"].append(i))
    monkeypatch.setattr(suggestion_scope, "delete_ids", lambda ids: env["deleted_ids"].extend(ids))
    monkeypatch.setattr(ts, "fetch_catalog_boost_map", lambda cat: dict(env["legacy_boosts"]))
    monkeypatch.setattr(ts, "delete_from_collection",
                        lambda *a: pytest.fail("seeding must not delete by category"))
    monkeypatch.setattr(ts, "upsert_suggestions", lambda e: env["upserted"].extend(e) or len(e))
    return env


async def test_seeding_one_shop_deletes_only_its_own_entries(seed_env):
    assert await suggestion_service.seed_suggestions_from_index(SHOP_B) == 1

    assert seed_env["deleted_catalog"] == [SHOP_B]
    (entry,) = seed_env["upserted"]
    assert entry["index_id"] == SHOP_B
    assert entry["id"] == f"catalog:{SHOP_B}:winter-snowboard:product"


async def test_identical_phrases_in_two_shops_get_distinct_ids():
    a = suggestion_service._make_id("catalog", "winter snowboard", "product", SHOP_A)
    b = suggestion_service._make_id("catalog", "winter snowboard", "product", SHOP_B)
    assert a != b
    # The pre-scoping form is unchanged, so old entries can still be found.
    assert suggestion_service._make_id("catalog", "winter snowboard", "product") == \
        "catalog:winter-snowboard:product"


async def test_operator_boost_survives_reseed(seed_env):
    seed_env["boosts"] = {f"catalog:{SHOP_B}:winter-snowboard:product": 5}

    await suggestion_service.seed_suggestions_from_index(SHOP_B)

    assert seed_env["upserted"][0]["boost"] == 5


async def test_pre_scoping_entry_is_retired_with_its_boost(seed_env):
    seed_env["legacy_boosts"] = {"catalog:winter-snowboard:product": 3, "catalog:other:product": 1}

    await suggestion_service.seed_suggestions_from_index(SHOP_B)

    assert seed_env["upserted"][0]["boost"] == 3
    # Only this seed's own phrase is retired; another legacy phrase is left alone.
    assert seed_env["deleted_ids"] == ["catalog:winter-snowboard:product"]


# ── Popular queries ───────────────────────────────────────────────────────────

async def test_popular_queries_are_kept_per_index(monkeypatch):
    conn = _Conn(rows=[{"index_id": SHOP_A, "q": "gift card", "freq": 9},
                       {"index_id": SHOP_B, "q": "gift card", "freq": 2},
                       {"index_id": None, "q": "perfume", "freq": 4}])
    upserted = []
    monkeypatch.setattr(suggestion_service, "get_pool", _pool(conn))
    monkeypatch.setattr(suggestion_service.ts, "upsert_suggestions", lambda e: upserted.extend(e) or len(e))

    assert await suggestion_service.run_nightly_aggregation() == 3

    assert "PARTITION BY index_id" in conn.sql
    by_id = {e["id"]: e for e in upserted}
    assert by_id[f"query:{SHOP_A}:gift-card:global"]["index_id"] == SHOP_A
    assert by_id[f"query:{SHOP_B}:gift-card:global"]["popularity"] == 2
    assert "index_id" not in by_id["query:perfume:global"]      # no index: stays global


# ── /v1/suggest ───────────────────────────────────────────────────────────────

async def test_suggest_scopes_by_index_and_falls_back_to_its_own_titles(monkeypatch):
    calls = {}

    async def scope(index_id):
        return SHOP_A, "product"

    def get_suggestions(q, category, limit, index_id=None):
        calls["index_id"] = index_id
        return []

    class _Multi:
        def perform(self, body, params):
            calls["collections"] = [s["collection"] for s in body["searches"]]
            return {"results": [{"hits": [{"document": {"title": "The Minimal Snowboard"}}]}]}

    class _Client:
        multi_search = _Multi()

    monkeypatch.setattr(catalog, "_resolve_suggest_scope", scope)
    monkeypatch.setattr(catalog.ts, "get_suggestions", get_suggestions)
    monkeypatch.setattr(catalog.ts, "get_client", lambda: _Client())
    monkeypatch.setattr(catalog, "_get_isp_collections",
                        lambda: pytest.fail("a scoped request must not search other indexes"))

    out = await catalog.suggest(q="snow", session_id="", limit=8, index_id="shopify-a", category=None)

    assert calls == {"index_id": SHOP_A, "collections": [ts.collection_name(SHOP_A)]}
    assert [s["text"] for s in out["suggestions"]] == ["The Minimal Snowboard"]


async def test_scope_resolves_slug_to_id(monkeypatch):
    monkeypatch.setattr(catalog, "get_pool", _pool(_Conn(row={"id": SHOP_A, "intent_label": "product"})))
    assert await catalog._resolve_suggest_scope("shopify-a") == (SHOP_A, "product")
    assert await catalog._resolve_suggest_scope(None) == (None, None)


@pytest.mark.parametrize("failure", ["unknown index", "database down"])
async def test_scoped_request_fails_closed(monkeypatch, failure):
    if failure == "unknown index":
        monkeypatch.setattr(catalog, "get_pool", _pool(_Conn(row=None)))
    else:
        async def down():
            raise ConnectionError("db down")
        monkeypatch.setattr(catalog, "get_pool", down)
    monkeypatch.setattr(catalog.ts, "get_suggestions",
                        lambda *a, **k: pytest.fail("must not search suggestions"))
    monkeypatch.setattr(catalog, "_get_isp_collections",
                        lambda: pytest.fail("must not search other indexes"))

    out = await catalog.suggest(q="snow", session_id="", limit=8, index_id="shopify-x", category=None)

    assert out == {"suggestions": [], "query": "snow"}


async def test_unscoped_request_still_searches_globally(monkeypatch):
    seen = {}

    def get_suggestions(q, category, limit, index_id=None):
        seen["args"] = (category, index_id)
        return [{"text": "kiwi"}]
    monkeypatch.setattr(catalog.ts, "get_suggestions", get_suggestions)

    out = await catalog.suggest(q="ki", session_id="", limit=8, index_id=None, category="fruit")

    assert out["suggestions"] == [{"text": "kiwi"}] and seen["args"] == ("fruit", None)
