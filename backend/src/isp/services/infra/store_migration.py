# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
The store-scope migration steps that touch existing rows, run by ``init_db``
after STORE_DDL. Safe with several backend instances starting at once and
safe to interrupt:

- **One at a time:** every step runs under a session advisory lock; another
  instance waits, then finds the work done. ``init_db`` holds the same lock
  (``locked``) for the whole schema, so STORE_DDL and ORDER_DDL are covered too.
- **Resumable:** each step checks what is already there. Backfills work in
  batches on rows still missing a value, so a restart carries on where it
  stopped.
- **Light locks:** foreign keys are added NOT VALID and validated separately
  (no long exclusive lock); ``cart_items.line_id`` is filled in batches instead
  of a volatile default that would rewrite the table; NOT NULL is proven by a
  validated check constraint first, so setting it doesn't scan the table; the
  unique index is built CONCURRENTLY, and a build left invalid by an
  interruption is dropped and rebuilt.

Must run on a connection that is not inside a transaction (CONCURRENTLY).
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

log = logging.getLogger(__name__)

LOCK_KEY = 74_201_180_01      # pg_advisory_lock key for these steps
BATCH = 5_000
LOCK_POLL_SECONDS = 0.2
LINE_INDEX = "cart_items_line_id"
LINE_CHECK = "cart_items_line_id_not_null"
_FOREIGN_KEYS = ("indexes", "search_pipelines", "carts")     # each gets <table>_store_id_fkey → stores


@asynccontextmanager
async def locked(conn):
    """Hold the schema lock on this session. Re-entrant: nesting on the same connection is fine.

    Waiters poll with pg_try_advisory_lock instead of blocking in pg_advisory_lock: a
    blocked call is an open transaction, and CREATE INDEX CONCURRENTLY in the holder
    waits for every open transaction, so the two would deadlock.
    """
    while not await conn.fetchval("SELECT pg_try_advisory_lock($1)", LOCK_KEY):
        await asyncio.sleep(LOCK_POLL_SECONDS)
    try:
        yield
    finally:
        await conn.execute("SELECT pg_advisory_unlock($1)", LOCK_KEY)


async def migrate(conn) -> None:
    async with locked(conn):
        for table in _FOREIGN_KEYS:
            await _store_foreign_key(conn, table)
        await _line_ids(conn)
        await _line_index(conn)
        await _bind_carts(conn)


async def _constraint(conn, name: str):
    return await conn.fetchrow("SELECT convalidated FROM pg_constraint WHERE conname = $1", name)


async def _store_foreign_key(conn, table: str) -> None:
    name = f"{table}_store_id_fkey"        # the name Postgres gave the inline REFERENCES of older versions
    found = await _constraint(conn, name)
    if found is None:
        await conn.execute(f"ALTER TABLE {table} ADD CONSTRAINT {name} "
                           f"FOREIGN KEY (store_id) REFERENCES stores(id) NOT VALID")
        found = await _constraint(conn, name)
    if not found["convalidated"]:
        await conn.execute(f"ALTER TABLE {table} VALIDATE CONSTRAINT {name}")


async def _fill_line_ids(conn) -> int:
    total = 0
    while True:
        done = await conn.execute(
            """UPDATE cart_items SET line_id = gen_random_uuid()
                WHERE ctid = ANY(ARRAY(SELECT ctid FROM cart_items WHERE line_id IS NULL LIMIT $1))""", BATCH)
        n = int(done.split()[-1])
        total += n
        if n == 0:
            return total


async def _line_ids(conn) -> None:
    await conn.execute("ALTER TABLE cart_items ADD COLUMN IF NOT EXISTS line_id UUID")
    col = await conn.fetchrow(
        """SELECT a.attnotnull, pg_get_expr(d.adbin, d.adrelid) AS dflt
             FROM pg_attribute a LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
            WHERE a.attrelid = 'cart_items'::regclass AND a.attname = 'line_id'""")
    if col["dflt"] is None:              # new rows get one from now on; existing rows are filled below
        await conn.execute("ALTER TABLE cart_items ALTER COLUMN line_id SET DEFAULT gen_random_uuid()")
    if col["attnotnull"]:
        return
    filled = await _fill_line_ids(conn)
    if filled:
        log.info("cart_items: filled line_id on %d rows", filled)
    if await _constraint(conn, LINE_CHECK) is None:
        await conn.execute(f"ALTER TABLE cart_items ADD CONSTRAINT {LINE_CHECK} CHECK (line_id IS NOT NULL) NOT VALID")
    await conn.execute(f"ALTER TABLE cart_items VALIDATE CONSTRAINT {LINE_CHECK}")
    await conn.execute("ALTER TABLE cart_items ALTER COLUMN line_id SET NOT NULL")   # uses the check: no scan
    await conn.execute(f"ALTER TABLE cart_items DROP CONSTRAINT {LINE_CHECK}")


async def _line_index(conn) -> None:
    valid = await conn.fetchval(
        """SELECT i.indisvalid FROM pg_class c JOIN pg_index i ON i.indexrelid = c.oid
            WHERE c.relname = $1 AND c.relkind = 'i'""", LINE_INDEX)
    if valid:
        return
    if valid is False:                   # an interrupted CONCURRENTLY build leaves an invalid index
        log.warning("Rebuilding invalid index %s", LINE_INDEX)
        await conn.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {LINE_INDEX}")
    await conn.execute(f"CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS {LINE_INDEX} ON cart_items (line_id)")


async def _bind_carts(conn) -> None:
    """Carts whose lines all come from one store are bound to it; mixed ones stay
    unbound until the browser claims them (split per store). Keyset batches, so
    carts that stay unbound are passed over, not revisited."""
    last = ""
    while True:
        ids = [r["id"] for r in await conn.fetch(
            "SELECT id FROM carts WHERE store_id IS NULL AND id > $1 ORDER BY id LIMIT $2", last, BATCH)]
        if not ids:
            return
        last = ids[-1]
        await conn.execute(
            """UPDATE carts c SET store_id = s.store_id
                 FROM (SELECT ci.cart_id, min(i.store_id) AS store_id, count(DISTINCT i.store_id) AS n
                         FROM cart_items ci JOIN indexes i ON i.id = ci.index_id
                        WHERE ci.cart_id = ANY($1::text[]) GROUP BY ci.cart_id) s
                WHERE c.id = s.cart_id AND c.store_id IS NULL AND s.n = 1""", ids)
