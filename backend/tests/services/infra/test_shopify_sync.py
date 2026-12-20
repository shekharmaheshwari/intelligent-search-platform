# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Shopify paging, throttle budget, incremental refresh and deletion reconciliation."""
from __future__ import annotations

import json

import httpx
import pytest

from isp.models import IndexMeta, IngestStatus, ShopifyConnectorConfig
from isp.routers import batch_ingest, shopify_ingest
from isp.services.infra.shopify import client as shopify_client, connector as sc, sync
from tests.services.infra.test_shopify_connector import Store, admin_node, storefront_product, use_store  # noqa: F401


# ── Paging and the scan record ───────────────────────────────────────────────

async def test_storefront_documents_arrive_page_by_page(use_store):
    use_store(Store(products=[storefront_product(i) for i in range(600)]))
    scan = sc.Scan()
    pages = [p async for p in sc.iter_documents(ShopifyConnectorConfig(store_url="demo"), scan)]
    assert [len(p) for p in pages] == [250, 250, 100]
    assert scan.fetched == 600 and scan.complete and len(scan.live_ids) == 600
    assert scan.stats.requests == 3


async def test_max_products_makes_the_scan_incomplete(use_store):
    use_store(Store(products=[storefront_product(i) for i in range(600)]))
    scan = sc.Scan()
    docs = [d async for p in sc.iter_documents(ShopifyConnectorConfig(store_url="demo", max_products=300), scan)
            for d in p]
    assert len(docs) == 300 and not scan.complete


async def test_excluded_products_are_recorded_as_gone(use_store):
    use_store(Store(products=[storefront_product(1), storefront_product(2, available=False)]))
    scan = sc.Scan()
    cfg = ShopifyConnectorConfig(store_url="demo", include_unavailable=False)
    docs = [d async for p in sc.iter_documents(cfg, scan) for d in p]
    assert [d["id"] for d in docs] == ["1001"] and scan.gone_ids == {"1002"}


async def test_admin_incremental_asks_for_changed_products_of_any_status(use_store):
    archived = admin_node(2) | {"status": "ARCHIVED"}
    store = use_store(Store(nodes=[admin_node(1) | {"status": "ACTIVE"}, archived]))
    scan = sc.Scan()
    cfg = ShopifyConnectorConfig(store_url="demo", access_token="shpat_test")
    docs = [d async for p in sc.iter_documents(cfg, scan, updated_since="2026-03-01T00:00:00Z") for d in p]
    query = json.loads(store.requests[0].content)["variables"]["query"]
    assert query == "updated_at:>'2026-03-01T00:00:00Z'"
    assert [d["id"] for d in docs] == ["2001"] and scan.gone_ids == {"2002"}


async def test_full_admin_scan_reads_active_products_only(use_store):
    store = use_store(Store(nodes=[admin_node(1)]))
    await sc.fetch_and_parse(ShopifyConnectorConfig(store_url="demo", access_token="shpat_test"))
    assert json.loads(store.requests[0].content)["variables"]["query"] == "status:active"


async def test_storefront_skips_unchanged_products_but_counts_them_live(use_store):
    old = storefront_product(1, updated_at="2026-01-01T00:00:00-05:00")
    new = storefront_product(2, updated_at="2026-06-01T10:00:00+02:00")
    use_store(Store(products=[old, new]))
    scan = sc.Scan()
    docs = [d async for p in sc.iter_documents(ShopifyConnectorConfig(store_url="demo"), scan,
                                               unchanged_before="2026-05-01T00:00:00Z") for d in p]
    assert [d["id"] for d in docs] == ["1002"]
    assert scan.live_ids == {"1001", "1002"} and scan.skipped == 1


async def test_throttled_queries_are_retried_and_counted(use_store):
    use_store(Store(nodes=[admin_node(1)], throttle_once=True))
    scan = sc.Scan()
    docs = [d async for p in sc.iter_documents(ShopifyConnectorConfig(store_url="demo", access_token="shpat_test"),
                                               scan) for d in p]
    assert len(docs) == 1 and scan.stats.retries == 1


async def test_throttle_waits_for_the_bucket_to_refill(monkeypatch):
    waits: list[float] = []

    async def fake_sleep(s):
        waits.append(s)

    monkeypatch.setattr(shopify_client, "sleep", fake_sleep)
    t = shopify_client.Throttle()
    await t.acquire()                                       # nothing known yet: no wait
    t.update({"extensions": {"cost": {"actualQueryCost": 100, "throttleStatus": {
        "maximumAvailable": 1000, "currentlyAvailable": 40, "restoreRate": 50}}}})
    await t.acquire()
    assert waits and waits[0] == pytest.approx(1.2, abs=0.05)   # (100 - 40) / 50
    assert shopify_client.throttle_for("a.myshopify.com") is shopify_client.throttle_for("a.myshopify.com")


# ── Watermark ────────────────────────────────────────────────────────────────

def test_watermark_overlap_and_fingerprint():
    fp = sync.fingerprint({"type": "shopify", "store_url": "demo", "access_token": "enc:v1:x"}, [], None)
    state = {"watermark": "2026-12-19T12:00:00Z", "fingerprint": fp}
    assert sync.changed_since(state, fp) == "2026-12-19T11:50:00Z"
    assert sync.changed_since(state, "other") is None
    assert sync.changed_since(None, fp) is None
    # The token value never affects the fingerprint, only whether there is one.
    same = sync.fingerprint({"type": "shopify", "store_url": "demo", "access_token": "enc:v1:y"}, [], None)
    none = sync.fingerprint({"type": "shopify", "store_url": "demo", "access_token": ""}, [], None)
    assert same == fp and none != fp


# ── Ingest: incremental, removals, reconciliation, failure safety ────────────

@pytest.fixture
def ingest_env(monkeypatch, use_store):
    env = {"settings": {}, "deleted": [], "written": [], "indexed": [], "doc_count": 5}

    async def get_setting(k):
        return env["settings"].get(k)

    async def set_setting(k, v):
        env["settings"][k] = v

    async def get_index(_id):
        return IndexMeta(id="idx", name="Shop", description="", created_at="2026-12-19T00:00:00Z",
                         doc_count=env["doc_count"], chunking={"enabled": False})

    async def nothing(*_a, **_k):
        return None

    async def plan(*_a, **_k):
        return None

    async def embed(_docs, _model):
        return None

    def upsert(_target, docs, _plan, **_k):
        env["written"] += [d["id"] for d in docs]
        return len(docs)

    from isp.routers import indexes as ix
    monkeypatch.setattr(sync.settings_service, "get_setting", get_setting)
    monkeypatch.setattr(sync.settings_service, "set_setting", set_setting)
    monkeypatch.setattr(shopify_ingest.index_service, "get_index", get_index)
    monkeypatch.setattr(shopify_ingest.index_service, "update_index", nothing)
    monkeypatch.setattr(batch_ingest.index_service, "set_status", nothing)
    monkeypatch.setattr(ix, "_chunking_plan", plan)
    monkeypatch.setattr(ix, "_embed_in_place", embed)
    monkeypatch.setattr(ix, "_upsert", upsert)
    monkeypatch.setattr(shopify_ingest.embedding_service, "get_current_model", lambda: "voyage-3")
    monkeypatch.setattr(shopify_ingest.ts, "create_collection", lambda *_a, **_k: None)
    monkeypatch.setattr(shopify_ingest.ts, "count_documents", lambda _i: 0)
    monkeypatch.setattr(shopify_ingest.ts, "export_documents",
                        lambda _i, _f, _flt: [{"id": i} for i in env["indexed"]])
    monkeypatch.setattr(shopify_ingest.ts, "delete_by_filter",
                        lambda _i, flt: env["deleted"].append(flt) or 1)
    env["use_store"] = use_store
    return env


async def _ingest(cfg: dict) -> IngestStatus:
    s = IngestStatus(index_id="idx", state="running")
    await shopify_ingest.ingest("idx", {"type": "shopify", **cfg}, [], s)
    return s


async def test_full_ingest_reconciles_deleted_products_and_saves_the_watermark(ingest_env):
    ingest_env["use_store"](Store(products=[storefront_product(1), storefront_product(2)]))
    ingest_env["indexed"] = ["1001", "1002", "1003"]                # 1003 was deleted in Shopify
    s = await _ingest({"store_url": "demo"})
    assert s.state == "done" and s.indexed == 2 and s.total == 2 and s.crawled == 2
    assert len(ingest_env["deleted"]) == 1 and "`1003`" in ingest_env["deleted"][0]
    assert "`1001`" not in ingest_env["deleted"][0]
    assert json.loads(ingest_env["settings"]["shopify_sync:idx"])["watermark"]


async def test_limited_ingest_never_deletes_unseen_products(ingest_env):
    ingest_env["use_store"](Store(products=[storefront_product(i) for i in range(3)]))
    ingest_env["indexed"] = ["1000", "1001", "1002", "1003"]
    await _ingest({"store_url": "demo", "max_products": 2})
    assert ingest_env["deleted"] == []
    assert not ingest_env["settings"].get("shopify_sync:idx")      # no watermark from a partial run


async def test_second_admin_run_is_incremental_and_does_not_reconcile(ingest_env):
    store = ingest_env["use_store"](Store(nodes=[admin_node(1)]))
    cfg = {"store_url": "demo", "access_token": "shpat_test"}
    await _ingest(cfg)
    ingest_env["indexed"] = ["2001", "2999"]
    ingest_env["deleted"].clear()
    store.requests.clear()
    await _ingest(cfg)
    query = json.loads(store.requests[0].content)["variables"]["query"]
    assert query.startswith("updated_at:>'")
    assert ingest_env["deleted"] == []                              # a change query proves nothing about 2999


async def test_sold_out_products_are_removed_on_refresh(ingest_env):
    ingest_env["use_store"](Store(products=[storefront_product(1), storefront_product(2, available=False)]))
    ingest_env["indexed"] = ["1001", "1002"]
    await _ingest({"store_url": "demo", "include_unavailable": False})
    assert any("`1002`" in f for f in ingest_env["deleted"])
    assert ingest_env["written"] == ["1001"]


async def test_failed_run_keeps_the_previous_watermark(ingest_env):
    ingest_env["settings"]["shopify_sync:idx"] = json.dumps({"watermark": "2026-01-01T00:00:00Z",
                                                             "fingerprint": "old"})
    ingest_env["use_store"](Store(products=[], storefront_status=500))
    with pytest.raises(Exception):
        await _ingest({"store_url": "demo"})
    assert json.loads(ingest_env["settings"]["shopify_sync:idx"])["watermark"] == "2026-01-01T00:00:00Z"


async def test_empty_store_is_never_reconciled_to_nothing(ingest_env):
    ingest_env["use_store"](Store(products=[]))
    ingest_env["indexed"] = ["1001"]
    await _ingest({"store_url": "demo"})
    assert ingest_env["deleted"] == []


async def test_partial_failure_keeps_the_previous_watermark(ingest_env, monkeypatch):
    from isp.routers import indexes as ix
    previous = json.dumps({"watermark": "2026-01-01T00:00:00Z", "fingerprint": "old"})
    ingest_env["settings"]["shopify_sync:idx"] = previous
    ingest_env["use_store"](Store(products=[storefront_product(1), storefront_product(2)]))
    monkeypatch.setattr(ix, "_upsert", lambda _t, docs, _p, **_k: len(docs) - 1)   # one product rejected
    s = await _ingest({"store_url": "demo"})
    assert s.state == "done" and s.failed == 1
    assert ingest_env["settings"]["shopify_sync:idx"] == previous
