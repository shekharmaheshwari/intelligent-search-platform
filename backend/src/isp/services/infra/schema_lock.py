# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
One advisory lock for schema changes, so backend instances starting together
take turns (``init_db`` holds it for the whole schema).

Waiters poll with pg_try_advisory_lock instead of blocking in pg_advisory_lock:
a blocked call is an open transaction, and CREATE INDEX CONCURRENTLY in the
holder waits for every open transaction, so the two would deadlock.
Re-entrant: nesting on the same connection is fine.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

LOCK_KEY = 74_201_180_01
POLL_SECONDS = 0.2


@asynccontextmanager
async def locked(conn):
    while not await conn.fetchval("SELECT pg_try_advisory_lock($1)", LOCK_KEY):
        await asyncio.sleep(POLL_SECONDS)
    try:
        yield
    finally:
        await conn.execute("SELECT pg_advisory_unlock($1)", LOCK_KEY)
