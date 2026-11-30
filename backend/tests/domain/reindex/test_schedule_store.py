# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""reindex.schedule_store against the real Postgres test DB. Skipped without DATABASE_URL."""
from __future__ import annotations
import os

import pytest

from isp.services.domain.reindex import schedule, schedule_store
from isp.services.infra import database as database_module

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="needs DATABASE_URL (Postgres)")

DAILY = dict(frequency="daily", every_hours=6, run_hour_utc=2, weekday=0, mode="rebuild")


@pytest.fixture(autouse=True)
async def _fresh_pool():
    database_module._pool = None
    yield
    if database_module._pool is not None:
        await database_module._pool.close()
        database_module._pool = None


@pytest.mark.asyncio
async def test_default_when_never_saved(test_index):
    s = await schedule_store.get_schedule(test_index["id"])
    assert (s.enabled, s.frequency, s.mode, s.enabled_at) == (False, "daily", "rebuild", None)


@pytest.mark.asyncio
async def test_enabled_at_kept_on_mode_change_reset_on_timing_change(test_index, db):
    idx = test_index["id"]
    await schedule_store.save_schedule(idx, enabled=True, **DAILY)
    await db.execute("UPDATE reindex_schedules SET enabled_at = 100 WHERE index_id = $1", idx)

    s = await schedule_store.save_schedule(idx, enabled=True, **{**DAILY, "mode": "refresh"})
    assert s.enabled_at == 100 and s.mode == "refresh"

    s = await schedule_store.save_schedule(idx, enabled=True, **{**DAILY, "frequency": "weekly"})
    assert s.enabled_at > 100

    s = await schedule_store.save_schedule(idx, enabled=False, **DAILY)
    assert s.enabled_at is None


@pytest.mark.asyncio
async def test_claim_once_per_slot(test_index, db):
    idx = test_index["id"]
    await schedule_store.save_schedule(idx, enabled=True, **DAILY)
    await db.execute("UPDATE reindex_schedules SET enabled_at = 100 WHERE index_id = $1", idx)
    v = (await schedule_store.get_schedule(idx)).version
    assert await schedule_store.claim(idx, 1000, 1001, v) == "rebuild"
    assert await schedule_store.claim(idx, 1000, 1002, v) is None


@pytest.mark.asyncio
async def test_claim_rejects_stale_version(test_index, db):
    idx = test_index["id"]
    first = await schedule_store.save_schedule(idx, enabled=True, **DAILY)
    await db.execute("UPDATE reindex_schedules SET enabled_at = 100 WHERE index_id = $1", idx)
    second = await schedule_store.save_schedule(idx, enabled=True, **{**DAILY, "mode": "refresh"})
    assert second.version == first.version + 1
    assert await schedule_store.claim(idx, 1000, 1001, first.version) is None
    assert await schedule_store.claim(idx, 1000, 1001, second.version) == "refresh"


@pytest.mark.asyncio
async def test_failures_pause_and_reenable_resets(test_index):
    idx = test_index["id"]
    await schedule_store.save_schedule(idx, enabled=True, **DAILY)
    for i in range(schedule.MAX_FAILURES - 1):
        assert not await schedule_store.record_result(idx, schedule.STATUS_ERROR, "401")
    assert await schedule_store.record_result(idx, schedule.STATUS_ERROR, "401")
    s = await schedule_store.get_schedule(idx)
    assert not s.enabled and s.enabled_at is None and s.failures == schedule.MAX_FAILURES

    s = await schedule_store.save_schedule(idx, enabled=True, **DAILY)
    assert s.enabled and s.failures == 0
