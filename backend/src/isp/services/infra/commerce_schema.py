# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Commerce tables and columns (stores, store scope, orders), created only when
COMMERCE_ENABLED is on. Off, ``init_db`` leaves the schema exactly as without
commerce; turning it on later creates and migrates everything on next start.
Turning it off again leaves what exists in place, unused; carts edited
meanwhile are given a new version when it comes back on.
"""
from __future__ import annotations

from isp.config import settings
from isp.services.infra import store_migration
from isp.services.infra.order_schema import ORDER_DDL
from isp.services.infra.store_schema import STORE_DDL


async def init(conn, on: bool | None = None) -> bool:
    """Run under init_db's schema lock. Returns whether anything ran."""
    if not (settings.commerce_enabled if on is None else on):
        return False
    await conn.execute(STORE_DDL)
    await store_migration.migrate(conn)       # batched, resumable steps on existing rows
    await conn.execute(ORDER_DDL)
    await retire_stale_versions(conn)
    return True


# A cart edited while commerce was off keeps its old version (off never writes
# store columns), so a live attempt for that version would be reused unpriced.
# carts.updated_at is kept either way: a cart changed after its live attempt
# was made gets a new version, and checkout prices it again. Only carts with a
# live attempt are looked at (partial unique index on live attempts).
_RETIRE_STALE = """
    UPDATE carts c SET version = c.version + 1
      FROM checkout_attempts a
     WHERE a.cart_id = c.id AND a.cart_version = c.version
       AND a.status IN ('creating', 'unknown', 'open')
       AND c.updated_at > a.created_at
"""


async def retire_stale_versions(conn) -> int:
    done = await conn.execute(_RETIRE_STALE)
    return int(done.split()[-1])
