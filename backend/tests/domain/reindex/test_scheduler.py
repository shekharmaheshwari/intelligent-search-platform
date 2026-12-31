# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
reindex.scheduler with an in-memory store (whose ``claim`` and
``record_result`` follow the same rules as the SQL) and fake jobs, so the
loop and the default runner are covered without Postgres or Typesense.
"""
from __future__ import annotations
from dataclasses import replace
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from isp.models import IngestStatus
from isp.services.domain.reindex import schedule, scheduler
from isp.services.domain.reindex.schedule import Schedule

NOW = datetime(2026, 11, 18, 3, 0, tzinfo=timezone.utc)
ENABLED_AT = int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp())


class FakeStore:
    def __init__(self, *schedules: Schedule):
        self.rows = {s.index_id: s for s in schedules}

    async def list_enabled(self):
        return [replace(s) for s in self.rows.values() if s.enabled]     # copies, like a DB read

    async def get_schedule(self, index_id):
        return replace(self.rows[index_id])

    def save(self, index_id, **changes):
        """Like save_schedule: apply the edit and bump the version."""
        s = self.rows[index_id]
        for k, v in changes.items():
            setattr(s, k, v)
        s.version += 1

    async def claim(self, index_id, slot, now, version):
        s = self.rows[index_id]
        if (s.enabled and s.enabled_at < slot and s.version == version
                and (s.last_run_at is None or s.last_run_at < slot)):
            s.last_run_at, s.last_status = now, schedule.STATUS_RUNNING
            return s.mode
        return None

    async def record_result(self, index_id, status, message):
        s = self.rows[index_id]
        s.last_status, s.last_message = status, message
        s.failures = s.failures + 1 if status == schedule.STATUS_ERROR else 0
        if s.failures >= schedule.MAX_FAILURES:
            s.enabled, s.enabled_at = False, None
            return True
        return False


def _s(index_id: str, **kw) -> Schedule:
    return Schedule(index_id=index_id, **{"enabled": True, "enabled_at": ENABLED_AT, **kw})


async def _run(store, run, now=NOW):
    with patch.object(scheduler, "schedule_store", store):
        return await scheduler.run_due(now, run=run)


@pytest.mark.asyncio
async def test_runs_due_index_with_its_mode():
    store = FakeStore(_s("a", mode="refresh"), _s("b"))
    calls = []

    async def run(idx, mode):
        calls.append((idx, mode))
        return schedule.STATUS_DONE, "5 documents indexed"

    assert await _run(store, run) == ["a", "b"]
    assert calls == [("a", "refresh"), ("b", "rebuild")]
    assert store.rows["a"].last_status == schedule.STATUS_DONE


@pytest.mark.asyncio
async def test_same_slot_runs_once():
    store = FakeStore(_s("a"))
    n = 0

    async def run(idx, mode):
        nonlocal n
        n += 1
        return schedule.STATUS_DONE, ""

    await _run(store, run)
    await _run(store, run)
    assert n == 1


@pytest.mark.asyncio
async def test_exception_is_recorded_and_others_still_run():
    store = FakeStore(_s("bad"), _s("good"))

    async def run(idx, mode):
        if idx == "bad":
            raise RuntimeError("boom")
        return schedule.STATUS_DONE, ""

    assert await _run(store, run) == ["bad", "good"]
    assert store.rows["bad"].last_status == schedule.STATUS_ERROR
    assert "boom" in store.rows["bad"].last_message


@pytest.mark.asyncio
async def test_pauses_after_repeated_failures_but_not_on_skips():
    store = FakeStore(_s("a", frequency="hourly", every_hours=1))

    async def fail(idx, mode):
        return schedule.STATUS_ERROR, "401"

    async def skip(idx, mode):
        return schedule.STATUS_SKIPPED, "busy"

    hour = lambda h: datetime(2026, 11, 18, h, 5, tzinfo=timezone.utc)  # noqa: E731
    await _run(store, fail, hour(1))
    await _run(store, skip, hour(2))      # resets the streak
    await _run(store, fail, hour(3))
    await _run(store, fail, hour(4))
    assert store.rows["a"].enabled
    await _run(store, fail, hour(5))
    assert not store.rows["a"].enabled
    assert await _run(store, fail, hour(6)) == []


# ── default runner ───────────────────────────────────────────────────────────

class FakeIndexes:
    """Stands in for index_service + the router's background jobs."""

    def __init__(self, meta, state="idle", outcome=None):
        self.meta, self.calls = meta, []
        self.status = IngestStatus(index_id="i", state=state)
        self.outcome = outcome or IngestStatus(index_id="i", state="done", indexed=7)

    async def get_index(self, _):
        return self.meta

    async def get_status(self, _):
        return self.status

    async def set_status(self, s):
        self.status = s

    def job(self, name):
        async def run(idx, cfg):
            self.calls.append((name, idx, cfg))
            self.status = self.outcome
        return run


def _patched(fake):
    from isp.routers import indexes
    from isp.services.domain import index_service
    return (patch.multiple(index_service, get_index=fake.get_index, get_status=fake.get_status,
                           set_status=fake.set_status),
            patch.multiple(indexes, _run_rebuild=fake.job("rebuild"), _run_ingest=fake.job("ingest")))


async def _default(fake, mode="rebuild"):
    a, b = _patched(fake)
    with a, b:
        return await scheduler._default_run("i", mode)


CONN = {"type": "sitemap", "url": "https://x/sitemap.xml", "max_pages": 10}


@pytest.mark.asyncio
async def test_default_run_uses_saved_connector_and_reports_outcome():
    fake = FakeIndexes(SimpleNamespace(connectors=[CONN], is_external=False))
    assert await _default(fake) == (schedule.STATUS_DONE, "7 documents indexed")
    assert fake.calls == [("rebuild", "i", CONN)]
    assert await _default(fake, "refresh") == (schedule.STATUS_DONE, "7 documents indexed")
    assert fake.calls[-1][0] == "ingest"


@pytest.mark.asyncio
async def test_default_run_refreshes_and_rebuilds_a_saved_s3_connector():
    s3 = {"type": "s3", "bucket": "b", "prefix": "data/"}
    fake = FakeIndexes(SimpleNamespace(connectors=[s3], is_external=False))
    assert await _default(fake, "refresh") == (schedule.STATUS_DONE, "7 documents indexed")
    assert await _default(fake, "rebuild") == (schedule.STATUS_DONE, "7 documents indexed")
    assert fake.calls == [("ingest", "i", s3), ("rebuild", "i", s3)]


@pytest.mark.asyncio
async def test_default_run_skips_when_index_busy():
    fake = FakeIndexes(SimpleNamespace(connectors=[CONN], is_external=False), state="running")
    status, _ = await _default(fake)
    assert status == schedule.STATUS_SKIPPED and fake.calls == []


@pytest.mark.asyncio
async def test_default_run_errors_without_connector_or_on_job_error():
    assert (await _default(FakeIndexes(SimpleNamespace(connectors=[], is_external=False))))[0] == schedule.STATUS_ERROR
    failing = FakeIndexes(SimpleNamespace(connectors=[CONN], is_external=False),
                          outcome=IngestStatus(index_id="i", state="error", error="HTTP 403"))
    assert await _default(failing) == (schedule.STATUS_ERROR, "HTTP 403")


# ── long batches: time is read before each index ─────────────────────────────

@pytest.mark.asyncio
async def test_late_index_is_claimed_at_its_real_start_and_not_rerun():
    """a's run takes 5 h; b is claimed at the time it actually starts, so the
    hourly slots that passed while it waited collapse into that one run."""
    from datetime import timedelta
    store = FakeStore(_s("a", frequency="hourly", every_hours=1),
                      _s("b", frequency="hourly", every_hours=1))
    clock_now = [NOW]
    runs = []

    async def run(idx, mode):
        runs.append(idx)
        if idx == "a":
            clock_now[0] = NOW + timedelta(hours=5, minutes=10)
        return schedule.STATUS_DONE, ""

    with patch.object(scheduler, "schedule_store", store):
        await scheduler.run_due(run=run, clock=lambda: clock_now[0])
        assert store.rows["b"].last_run_at == int(clock_now[0].timestamp())
        # Next tick: a is due for the slot that passed during its run, b is not.
        await scheduler.run_due(run=run, clock=lambda: clock_now[0] + timedelta(minutes=1))
    assert runs == ["a", "b", "a"]


# ── shutdown during a run ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_shutdown_mid_run_records_interrupted_and_unsticks_status():
    import asyncio
    store = FakeStore(_s("a"))
    statuses = {"a": IngestStatus(index_id="a", state="running", total=10, indexed=4)}
    started = asyncio.Event()

    async def run(idx, mode):
        started.set()
        await asyncio.Event().wait()             # a long job, cancelled by shutdown

    async def get_status(idx):
        return statuses[idx]

    async def set_status(s):
        statuses[s.index_id] = s

    from isp.services.domain import index_service
    with patch.object(scheduler, "schedule_store", store), \
         patch.object(index_service, "get_status", get_status), \
         patch.object(index_service, "set_status", set_status), \
         patch.object(scheduler, "_default_run", run):
        scheduler._task = asyncio.create_task(scheduler.run_due(NOW))
        await started.wait()
        await scheduler.stop()                   # cancels and waits for cleanup

    assert scheduler._task is None
    assert statuses["a"].state == "error" and "shut down" in statuses["a"].error
    assert statuses["a"].indexed == 4
    s = store.rows["a"]
    assert s.last_status == schedule.STATUS_INTERRUPTED
    assert s.failures == 0 and s.enabled         # not counted as a failure


@pytest.mark.asyncio
async def test_stop_without_a_running_loop_is_a_no_op():
    scheduler._task = None
    await scheduler.stop()


# ── schedule edited while the batch is running ───────────────────────────────

@pytest.mark.asyncio
async def test_edit_during_batch_is_honoured():
    """b is hourly when the batch starts; at 03:00 (during a's run) it is changed
    to daily at 20:00. When the batch reaches b at 04:00 it must not run."""
    from datetime import timedelta
    store = FakeStore(_s("a", frequency="hourly", every_hours=1),
                      _s("b", frequency="hourly", every_hours=1))
    t = [NOW - timedelta(minutes=30)]            # 02:30
    runs = []

    async def run(idx, mode):
        runs.append(idx)
        if idx == "a":
            store.save("b", frequency="daily", run_hour_utc=20,
                       enabled_at=int(NOW.timestamp()))            # edited at 03:00
            t[0] = NOW + timedelta(hours=1)                         # a finishes at 04:00
        return schedule.STATUS_DONE, ""

    with patch.object(scheduler, "schedule_store", store):
        await scheduler.run_due(run=run, clock=lambda: t[0])
    assert runs == ["a"]
    assert store.rows["b"].last_run_at is None


@pytest.mark.asyncio
async def test_claim_rejects_a_copy_older_than_the_saved_schedule():
    store = FakeStore(_s("a"))
    stale = await store.get_schedule("a")
    store.save("a", mode="refresh")
    slot = int(schedule.latest_slot(stale, NOW).timestamp())
    assert await store.claim("a", slot, int(NOW.timestamp()), stale.version) is None
    assert await store.claim("a", slot, int(NOW.timestamp()), stale.version + 1) == "refresh"
