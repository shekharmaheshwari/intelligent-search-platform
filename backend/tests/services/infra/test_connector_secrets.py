# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Connector secrets: encrypted at rest, write-only through the API, rotatable."""
from __future__ import annotations

import json

import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.testclient import TestClient

from isp.models import IndexMeta, ShopifyConnectorConfig
from isp.routers import indexes as idx_router
from isp.routers import shopify_connector as router_mod
from isp.services.infra import connector_secrets as cs
from isp.services.infra.shopify import connector as shopify_connector

TOKEN = "shpat_secret_value"


@pytest.fixture(autouse=True)
def key(monkeypatch):
    k = Fernet.generate_key().decode()
    monkeypatch.setenv(cs.ENV_KEY, k)
    cs.reset_key_cache()
    yield k
    cs.reset_key_cache()


def _meta(connectors):
    return IndexMeta(id="abc123", name="Shop", description="", created_at="2026-12-19T00:00:00Z",
                     connectors=connectors)


# ── seal / reveal / prepare / redact ─────────────────────────────────────────

async def test_seal_and_reveal_round_trip():
    sealed = await cs.seal(TOKEN)
    assert sealed.startswith(cs.PREFIX) and TOKEN not in sealed
    assert await cs.seal(sealed) == sealed                     # not double-encrypted
    assert await cs.reveal(sealed) == TOKEN
    assert await cs.seal("") == "" and await cs.reveal(None) == ""


async def test_legacy_plaintext_token_still_works():
    assert await cs.reveal(TOKEN) == TOKEN


async def test_wrong_key_gives_a_clear_error(monkeypatch):
    sealed = await cs.seal(TOKEN)
    monkeypatch.setenv(cs.ENV_KEY, Fernet.generate_key().decode())
    cs.reset_key_cache()
    with pytest.raises(ValueError, match="CONNECTOR_SECRET_KEY"):
        await cs.reveal(sealed)


async def test_prepare_keeps_replaces_and_removes():
    saved = {"type": "shopify", "access_token": await cs.seal("shpat_old")}
    kept = await cs.prepare({"type": "shopify", "access_token": None}, saved)
    assert await cs.reveal(kept["access_token"]) == "shpat_old"
    replaced = await cs.prepare({"type": "shopify", "access_token": " shpat_new "}, saved)
    assert await cs.reveal(replaced["access_token"]) == "shpat_new"
    assert (await cs.prepare({"type": "shopify", "access_token": ""}, saved))["access_token"] == ""
    # A legacy plaintext token is encrypted the next time it's saved.
    legacy = await cs.prepare({"type": "shopify", "access_token": None}, {"type": "shopify", "access_token": TOKEN})
    assert cs.is_sealed(legacy["access_token"])
    # A saved connector of another type is never a source of secrets.
    other = await cs.prepare({"type": "shopify", "access_token": None}, {"type": "rest", "access_token": "x"})
    assert other["access_token"] == ""


def test_redact():
    out = cs.redact({"type": "shopify", "access_token": "enc:v1:abc", "store_url": "demo"})
    assert out == {"type": "shopify", "access_token": "", "access_token_saved": True, "store_url": "demo"}
    assert cs.redact({"type": "rest", "url": "x"}) == {"type": "rest", "url": "x"}


def test_index_responses_never_include_the_token():
    meta = _meta([{"type": "shopify", "store_url": "demo", "access_token": "enc:v1:abc"}])
    dumped = meta.model_dump_json()
    assert "enc:v1" not in dumped and json.loads(dumped)["connectors"][0]["access_token_saved"] is True
    assert meta.connectors[0]["access_token"] == "enc:v1:abc"     # storage still sees the stored value


# ── API ──────────────────────────────────────────────────────────────────────

def _client(monkeypatch, meta):
    saved = []

    async def resolve(_id):
        return meta

    async def update_index(m):
        saved.append([dict(c) for c in m.connectors])

    monkeypatch.setattr(idx_router, "_resolve_index", resolve)
    monkeypatch.setattr(router_mod.index_service, "get_index", resolve)
    monkeypatch.setattr(router_mod.index_service, "update_index", update_index)
    app = FastAPI()
    app.include_router(router_mod.router, prefix="/v1")
    return TestClient(app), saved


def test_save_encrypts_and_response_hides_the_token(monkeypatch):
    client, saved = _client(monkeypatch, _meta([]))
    r = client.post("/v1/indexes/abc123/connectors/shopify", json={"store_url": "demo", "access_token": TOKEN})
    assert r.status_code == 200
    assert TOKEN not in r.text and r.json()["connectors"][0]["access_token_saved"] is True
    stored = saved[-1][0]["access_token"]
    assert cs.is_sealed(stored) and TOKEN not in stored


async def test_save_without_a_token_keeps_the_saved_one(monkeypatch):
    sealed = await cs.seal(TOKEN)
    meta = _meta([{"type": "shopify", "store_url": "demo", "access_token": sealed}])
    client, saved = _client(monkeypatch, meta)
    r = client.post("/v1/indexes/abc123/connectors/shopify", json={"store_url": "demo", "access_token": None})
    assert r.status_code == 200 and saved[-1][0]["access_token"] == sealed
    r = client.post("/v1/indexes/abc123/connectors/shopify", json={"store_url": "demo", "access_token": ""})
    assert saved[-1][0]["access_token"] == "" and r.json()["connectors"][0]["access_token_saved"] is False


async def test_rebuild_keeps_the_saved_token(monkeypatch):
    """The Rebuild dialog sends access_token=null; the saved (encrypted) token must survive."""
    sealed = await cs.seal(TOKEN)
    meta = _meta([{"type": "shopify", "store_url": "demo", "access_token": sealed}])
    stored = []

    async def get_index(_id):
        return meta

    async def update_index(m):
        stored.append([dict(c) for c in m.connectors])
        raise RuntimeError("stop after the config is saved")

    async def noop(*_a, **_k):
        return None

    async def acquire(_id):
        return "lock"

    from isp.services.infra import job_lock
    monkeypatch.setattr(job_lock, "acquire", acquire)
    monkeypatch.setattr(job_lock, "heartbeat", noop)
    monkeypatch.setattr(job_lock, "release", noop, raising=False)
    monkeypatch.setattr(idx_router.index_service, "get_index", get_index)
    monkeypatch.setattr(idx_router.index_service, "update_index", update_index)
    monkeypatch.setattr(idx_router.index_service, "set_status", noop)
    await idx_router._run_rebuild("abc123", ShopifyConnectorConfig(store_url="demo").model_dump() | {"type": "shopify"})
    assert stored and stored[0][0]["access_token"] == sealed


async def test_fetch_uses_the_decrypted_token(monkeypatch):
    seen = {}

    async def admin_pages(_http, _host, cfg, _limit, **_kw):
        seen["token"] = cfg.access_token
        return
        yield

    monkeypatch.setattr(shopify_connector.admin, "iter_pages", admin_pages)
    await shopify_connector.fetch_raw_items(ShopifyConnectorConfig(store_url="demo",
                                                                   access_token=await cs.seal(TOKEN)))
    assert seen["token"] == TOKEN


# ── Rotation ─────────────────────────────────────────────────────────────────

async def test_rotate_re_encrypts_with_the_new_key(monkeypatch, key):
    old_sealed = await cs.seal(TOKEN)
    meta = _meta([{"type": "shopify", "store_url": "demo", "access_token": old_sealed}])
    updated = []

    async def list_indexes():
        return [meta]

    async def update_index(m):
        updated.append(m)

    from isp.services.domain import index_service
    monkeypatch.setattr(index_service, "list_indexes", list_indexes)
    monkeypatch.setattr(index_service, "update_index", update_index)
    monkeypatch.setattr(cs, "_rotate_payment_keys", _no_payment_keys)
    monkeypatch.setenv(cs.ENV_KEY, Fernet.generate_key().decode())

    assert await cs.rotate(key) == 1
    new_sealed = meta.connectors[0]["access_token"]
    assert updated and new_sealed != old_sealed
    assert await cs.reveal(new_sealed) == TOKEN
    assert await cs.rotate(key) == 0                           # already rotated: nothing to do


async def _no_payment_keys(_old):
    return 0


async def test_rotate_re_encrypts_payment_connection_keys(monkeypatch, key):
    import json
    old_sealed = await cs.seal("sk_test_x")
    rows = {"c1": {"secret_key": old_sealed, "webhook_secret": ""}}

    class Conn:
        async def fetch(self, _sql):
            return [{"id": k, "secrets": json.dumps(v)} for k, v in rows.items()]

        async def execute(self, _sql, cid, secrets):
            rows[cid] = json.loads(secrets)

    class Acquire:
        async def __aenter__(self):
            return Conn()

        async def __aexit__(self, *_):
            return False

    class Pool:
        def acquire(self):
            return Acquire()

    async def get_pool():
        return Pool()

    from isp.services.infra import database
    monkeypatch.setattr(database, "get_pool", get_pool)
    monkeypatch.setenv(cs.ENV_KEY, Fernet.generate_key().decode())
    cs.reset_key_cache()

    assert await cs._rotate_payment_keys(Fernet(key.encode())) == 1
    assert rows["c1"]["secret_key"] != old_sealed
    assert await cs.reveal(rows["c1"]["secret_key"]) == "sk_test_x"
    assert await cs._rotate_payment_keys(Fernet(key.encode())) == 0
