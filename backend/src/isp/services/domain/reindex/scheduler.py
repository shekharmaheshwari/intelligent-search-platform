# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Background loop that runs scheduled reindexes.

Started from the app lifespan (``start()``/``stop()``). Every
``TICK_SECONDS`` it calls ``run_due()``, which lists enabled schedules,
claims each due one (``schedule_store.claim``, so only one API instance
runs it), runs it and records the outcome.

Indexes run one at a time, so a batch of schedules never floods the source
sites or the embedding provider. A failure on one index is recorded on its
schedule and doesn't stop the others; the loop itself never dies.

A run reuses the same background jobs as the Rebuild button and the ingest
endpoints, with the index's saved connector config, so it gets the same
locking, extensions, chunking and status reporting.

Set ``REINDEX_SCHEDULER_ENABLED=false`` to turn the loop off on an instance.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from contextlib import suppress
from typing import Awaitable, Callable

from isp.services.domain.reindex import schedule, schedule_store

log = logging.getLogger(__name__)

TICK_SECONDS = 60
# How long shutdown waits for an interrupted run to record its outcome.
STOP_TIMEOUT_SECONDS = 10
INTERRUPTED_MESSAGE = "Interrupted: the API shut down during this run"

# (index_id, mode) -> (last_status, last_message)
Runner = Callable[[str, str], Awaitable[tuple[str, str]]]

_task: asyncio.Task | None = None


async def _default_run(index_id: str, mode: str) -> tuple[str, str]:
    """Run one reindex with the saved connector, through the regular ingest jobs."""
    from isp.models import IngestStatus
    from isp.routers import indexes as jobs
    from isp.services.domain import index_service

    meta = await index_service.get_index(index_id)
    if not meta:
        return schedule.STATUS_ERROR, "Index not found"
    reason = schedule.unschedulable_reason(meta, mode)
    if reason:
        return schedule.STATUS_ERROR, reason
    current = await index_service.get_status(index_id)
    if current.state in ("running", "queued"):
        return schedule.STATUS_SKIPPED, "An ingest or rebuild for this index was already in progress"

    await index_service.set_status(IngestStatus(index_id=index_id, state="queued"))
    job = jobs._run_rebuild if mode == "rebuild" else jobs._run_ingest
    await job(index_id, dict(schedule.saved_connector(meta)))
    return schedule.describe_result(await index_service.get_status(index_id))


async def _record_interrupted(index_id: str) -> None:
    """
    Shutdown cancelled a run. The ingest/rebuild job released its lock in its
    ``finally`` but never wrote its final status, which would stay "running"
    and block later scheduled runs and manual rebuilds (409). Write both outcomes.
    """
    from isp.models import IngestStatus
    from isp.services.domain import index_service
    try:
        current = await index_service.get_status(index_id)
        if current.state in ("running", "queued"):
            await index_service.set_status(IngestStatus(
                index_id=index_id, state="error", error=INTERRUPTED_MESSAGE,
                total=current.total, indexed=current.indexed,
            ))
        await schedule_store.record_result(index_id, schedule.STATUS_INTERRUPTED, INTERRUPTED_MESSAGE)
    except Exception:
        log.exception("reindex schedule: could not record interrupted run for index %s", index_id)


async def run_due(now: datetime | None = None, *, run: Runner | None = None,
                  clock: Callable[[], datetime] | None = None) -> list[str]:
    """
    Run every due schedule once. Returns the ids of the indexes this call ran.

    Indexes run one after another, so the time is read again before each one:
    an index reached hours into a batch is claimed for the slot that is current
    when it actually starts, and slots that passed while it waited collapse
    into this one run. ``now`` pins the time (tests); ``clock`` supplies it.
    """
    if clock is None:
        clock = (lambda: now) if now is not None else (lambda: datetime.now(timezone.utc))
    run = run or _default_run
    ran: list[str] = []
    for listed in await schedule_store.list_enabled():
        # Earlier runs in this batch can take hours: decide on the schedule as
        # saved now, not the copy listed at the start. The claim then checks the
        # version, in case it is saved again between this read and the claim.
        s = await schedule_store.get_schedule(listed.index_id)
        current = clock()
        if not schedule.is_due(s, current):
            continue
        slot = int(schedule.latest_slot(s, current).timestamp())
        mode = await schedule_store.claim(s.index_id, slot, int(current.timestamp()), s.version)
        if mode is None:
            continue  # another instance claimed it, or the schedule was just saved
        log.info("reindex schedule: %s index %s", mode, s.index_id)
        try:
            status, message = await run(s.index_id, mode)
        except asyncio.CancelledError:
            log.warning("reindex schedule: run for index %s interrupted by shutdown", s.index_id)
            await _record_interrupted(s.index_id)
            raise
        except Exception as exc:
            log.exception("reindex schedule: run failed for index %s", s.index_id)
            status, message = schedule.STATUS_ERROR, f"{type(exc).__name__}: {exc}"
        if await schedule_store.record_result(s.index_id, status, message):
            log.warning("reindex schedule: paused index %s after %d failed runs",
                        s.index_id, schedule.MAX_FAILURES)
        ran.append(s.index_id)
    return ran


async def _loop() -> None:
    while True:
        try:
            await run_due()
        except Exception:
            log.exception("reindex schedule: check failed; retrying next tick")
        await asyncio.sleep(TICK_SECONDS)


def start() -> None:
    """Start the loop unless disabled by config. Returns immediately."""
    global _task
    from isp.config import settings
    if not settings.reindex_scheduler_enabled:
        log.info("Reindex scheduler is OFF on this instance.")
        return
    if _task is None or _task.done():
        _task = asyncio.create_task(_loop())


async def stop() -> None:
    """Cancel the loop and wait (briefly) for an interrupted run to record its outcome."""
    global _task
    task, _task = _task, None
    if task is None:
        return
    task.cancel()
    with suppress(asyncio.CancelledError, asyncio.TimeoutError):
        await asyncio.wait_for(task, STOP_TIMEOUT_SECONDS)
