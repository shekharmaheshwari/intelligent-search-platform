# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
store_migration: locked, resumable, light-lock steps. Runs only against an
empty test database (CHECKOUT_TEST_DATABASE_URL), never the real one.
"""
from __future__ import annotations

import asyncio
import os
import uuid

import asyncpg
import pytest

from isp.config import settings
from isp.services.infra import database, store_migration as m

DSN = os.environ.get("CHECKOUT_TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not DSN, reason="CHECKOUT_TEST_DATABASE_URL not set")


@pytest.fixture
async def conn(monkeypatch):
    monkeypatch.setattr(settings, "database_url", DSN)
    database._pool = None
    await database.init_db()
    c = await asyncpg.connect(DSN)
    yield c
    await m.migrate(c)                      # leave the schema finished for other tests
    await c.close()
    pool = await database.get_pool()
    await pool.close()
    database._pool = None


async def _state(c):
    return await c.fetchrow(
        """SELECT (SELECT attnotnull FROM pg_attribute WHERE attrelid = 'cart_items'::regclass AND attname = 'line_id') AS notnull,
                  (SELECT indisvalid FROM pg_index i JOIN pg_class x ON x.oid = i.indexrelid WHERE x.relname = 'cart_items_line_id') AS index_ok,
                  (SELECT bool_and(convalidated) FROM pg_constraint WHERE conname LIKE '%\\_store\\_id\\_fkey') AS fks_ok,
                  (SELECT count(*) FROM cart_items WHERE line_id IS NULL) AS missing""")


async def _cart_with(c, store_index_pairs):
    cid = f"mig-{uuid.uuid4().hex[:8]}"
    await c.execute("INSERT INTO carts (id) VALUES ($1)", cid)
    for n, idx in enumerate(store_index_pairs):
        await c.execute("""INSERT INTO cart_items (cart_id, page_id, index_id, doc_id, quantity, unit_price_cents)
                           VALUES ($1, 'p', $2, $3, 1, 100)""", cid, idx, f"d{n}")
    return cid


async def _index(c, store):
    iid = uuid.uuid4().hex[:12]
    await c.execute("INSERT INTO stores (id, name) VALUES ($1, $2) ON CONFLICT DO NOTHING", store, store)
    await c.execute("INSERT INTO indexes (id, name, created_at, store_id) VALUES ($1, $1, 'now', $2)", iid, store)
    return iid


async def test_running_twice_changes_nothing(conn):
    await m.migrate(conn)
    before = await _state(conn)
    await m.migrate(conn)
    assert await _state(conn) == before
    assert (before["notnull"], before["index_ok"], before["fks_ok"], before["missing"]) == (True, True, True, 0)


async def test_partly_filled_line_ids_resume(conn, monkeypatch):
    iid = await _index(conn, "default")
    await conn.execute("ALTER TABLE cart_items ALTER COLUMN line_id DROP NOT NULL, ALTER COLUMN line_id DROP DEFAULT")
    cid = await _cart_with(conn, [iid] * 7)
    await conn.execute("UPDATE cart_items SET line_id = NULL WHERE cart_id = $1", cid)
    monkeypatch.setattr(m, "BATCH", 3)                         # several batches, as after an interruption
    await m.migrate(conn)
    s = await _state(conn)
    assert (s["missing"], s["notnull"]) == (0, True)
    assert await conn.fetchval("SELECT count(DISTINCT line_id) FROM cart_items WHERE cart_id = $1", cid) == 7
    assert await conn.fetchval("SELECT 1 FROM pg_constraint WHERE conname = $1", m.LINE_CHECK) is None


async def test_invalid_index_from_an_interrupted_build_is_rebuilt(conn):
    await conn.execute("""UPDATE pg_index SET indisvalid = false
                           WHERE indexrelid = 'cart_items_line_id'::regclass""")
    assert (await _state(conn))["index_ok"] is False
    await m.migrate(conn)
    assert (await _state(conn))["index_ok"] is True


async def test_unvalidated_foreign_key_is_validated(conn):
    await conn.execute("ALTER TABLE carts DROP CONSTRAINT carts_store_id_fkey")
    await conn.execute("ALTER TABLE carts ADD CONSTRAINT carts_store_id_fkey FOREIGN KEY (store_id) REFERENCES stores(id) NOT VALID")
    await m.migrate(conn)
    assert await conn.fetchval("SELECT convalidated FROM pg_constraint WHERE conname = 'carts_store_id_fkey'") is True


async def test_carts_bound_in_batches_and_mixed_ones_left(conn, monkeypatch):
    a, b = await _index(conn, "default"), await _index(conn, f"s-{uuid.uuid4().hex[:6]}")
    single = [await _cart_with(conn, [a, a]) for _ in range(5)]
    mixed = await _cart_with(conn, [a, b])
    empty = await _cart_with(conn, [])
    monkeypatch.setattr(m, "BATCH", 2)
    await m.migrate(conn)
    rows = dict(await conn.fetch("SELECT id, store_id FROM carts WHERE id = ANY($1::text[])", [*single, mixed, empty]))
    assert all(rows[c] == "default" for c in single)
    assert rows[mixed] is None and rows[empty] is None


async def test_instances_starting_together_take_turns(conn):
    others = [await asyncpg.connect(DSN) for _ in range(3)]
    try:
        await asyncio.gather(*(m.migrate(c) for c in others))
    finally:
        for c in others:
            await c.close()
    s = await _state(conn)
    assert (s["notnull"], s["index_ok"], s["fks_ok"]) == (True, True, True)


async def test_concurrent_init_db_on_a_fresh_database(monkeypatch):
    """Several instances starting at once on an empty database: the whole schema
    (STORE_DDL, the migration steps, ORDER_DDL) runs one instance at a time."""
    name = f"isp_race_{uuid.uuid4().hex[:8]}"
    admin = await asyncpg.connect(DSN)
    await admin.execute(f'CREATE DATABASE "{name}"')
    fresh = DSN.rsplit("/", 1)[0] + "/" + name
    monkeypatch.setattr(settings, "database_url", fresh)
    old_pool, database._pool = database._pool, None
    try:
        await database.get_pool()
        await asyncio.gather(*(database.init_db() for _ in range(4)))
        c = await asyncpg.connect(fresh)
        try:
            s = await _state(c)
            assert (s["notnull"], s["index_ok"], s["fks_ok"]) == (True, True, True)
            assert await c.fetchval("SELECT to_regclass('orders') IS NOT NULL")
        finally:
            await c.close()
    finally:
        await database._pool.close()
        database._pool = old_pool
        await admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')
        await admin.close()


async def test_commerce_off_creates_no_commerce_schema(monkeypatch):
    """Off, init_db leaves the schema as without commerce; on, it adds it."""
    from isp.services.infra import commerce_schema
    name = f"isp_off_{uuid.uuid4().hex[:8]}"
    admin = await asyncpg.connect(DSN)
    await admin.execute(f'CREATE DATABASE "{name}"')
    fresh = DSN.rsplit("/", 1)[0] + "/" + name
    monkeypatch.setattr(settings, "database_url", fresh)
    monkeypatch.setattr(settings, "commerce_enabled", False)
    old_pool, database._pool = database._pool, None
    try:
        await database.init_db()
        c = await asyncpg.connect(fresh)
        try:
            assert await c.fetchval("SELECT to_regclass('stores') IS NULL AND to_regclass('orders') IS NULL")
            assert not await c.fetchval("SELECT count(*) FROM information_schema.columns "
                                        "WHERE column_name IN ('store_id', 'line_id') AND table_schema = 'public'")
            # Pipelines save without touching store columns.
            from isp.services.domain.pipeline.models import Pipeline, PipelineSource
            from isp.services.infra.pipeline.pg_repository import PgPipelineRepository
            await c.execute("INSERT INTO indexes (id, name, created_at) VALUES ('ix1', 'a', 'now'), ('ix2', 'b', 'now')")
            saved = await PgPipelineRepository(database.get_pool).save(Pipeline(
                id="pl1", slug="pl1", name="P",
                sources=(PipelineSource(index_id="ix1", label="A"), PipelineSource(index_id="ix2", label="B", position=1))))
            assert saved.id == "pl1"
            assert await commerce_schema.init(c, on=True)
            assert await c.fetchval("SELECT to_regclass('stores') IS NOT NULL AND to_regclass('orders') IS NOT NULL")
        finally:
            await c.close()
    finally:
        await database._pool.close()
        database._pool = old_pool
        await admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')
        await admin.close()
