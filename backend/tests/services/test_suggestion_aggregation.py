# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""The nightly query-suggestion job compares search_events.created_at (epoch ms) with an epoch-ms cutoff."""
from __future__ import annotations

import time

from isp.services.domain import suggestion_service


class _Conn:
    def __init__(self):
        self.sql = None
        self.args = None

    async def fetch(self, sql, *args):
        self.sql, self.args = sql, args
        return [{"q": "perfume", "freq": 3}]


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class _Ctx:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *exc):
                return False
        return _Ctx()


async def test_cutoff_is_epoch_milliseconds(monkeypatch):
    conn = _Conn()

    async def get_pool():
        return _Pool(conn)

    upserted = []
    monkeypatch.setattr(suggestion_service, "get_pool", get_pool)
    monkeypatch.setattr(suggestion_service.ts, "upsert_suggestions", lambda e: upserted.extend(e) or len(e))

    assert await suggestion_service.run_nightly_aggregation() == 1
    assert "NOW()" not in conn.sql and "created_at > $1" in conn.sql
    (cutoff,) = conn.args
    expected = (time.time() - 30 * 86400) * 1000
    assert isinstance(cutoff, int) and abs(cutoff - expected) < 60_000
    assert upserted[0]["query"] == "perfume" and upserted[0]["popularity"] == 3
