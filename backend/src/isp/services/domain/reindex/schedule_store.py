# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Postgres persistence for per-index reindex schedules (``reindex_schedules``;
see ``schedule`` for the semantics).

``claim()`` is the only coordination between API instances: one conditional
UPDATE, so when several instances find the same due run exactly one gets a
row back. The ingest itself is still guarded by the per-index Redis job lock.
"""
from __future__ import annotations

import time

from isp.services.domain.reindex.schedule import MAX_FAILURES, STATUS_ERROR, STATUS_RUNNING, Schedule
from isp.services.infra.database import get_pool

_COLUMNS = (
    "index_id, enabled, frequency, every_hours, run_hour_utc, weekday, mode, enabled_at, "
    "last_run_at, last_finished_at, last_status, last_message, failures, version"
)


def _row_to_schedule(row) -> Schedule:
    d = dict(row)
    d["last_status"] = d["last_status"] or ""
    d["last_message"] = d["last_message"] or ""
    return Schedule(**d)


async def get_schedule(index_id: str) -> Schedule:
    """The stored schedule, or a disabled default when none was saved."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"SELECT {_COLUMNS} FROM reindex_schedules WHERE index_id = $1", index_id)
    return _row_to_schedule(row) if row else Schedule(index_id=index_id)


async def save_schedule(index_id: str, *, enabled: bool, frequency: str, every_hours: int,
                        run_hour_utc: int, weekday: int, mode: str) -> Schedule:
    """
    Create or update a schedule. Callers validate the values.

    ``enabled_at`` is set to now when the schedule is turned on or its timing
    changes while on (so the change starts from the next slot), kept when only
    ``mode`` changes, and cleared when turned off. Turning a schedule on also
    resets the failure streak. Run history (``last_*``) is kept.
    """
    now = int(time.time())
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"""
            INSERT INTO reindex_schedules AS r
                (index_id, enabled, frequency, every_hours, run_hour_utc, weekday, mode,
                 enabled_at, updated_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7, CASE WHEN $2 THEN $8::BIGINT END, $8)
            ON CONFLICT (index_id) DO UPDATE SET
                enabled      = EXCLUDED.enabled,
                frequency    = EXCLUDED.frequency,
                every_hours  = EXCLUDED.every_hours,
                run_hour_utc = EXCLUDED.run_hour_utc,
                weekday      = EXCLUDED.weekday,
                mode         = EXCLUDED.mode,
                enabled_at   = CASE
                    WHEN NOT EXCLUDED.enabled THEN NULL
                    WHEN r.enabled
                         AND (r.frequency, r.every_hours, r.run_hour_utc, r.weekday)
                           = (EXCLUDED.frequency, EXCLUDED.every_hours,
                              EXCLUDED.run_hour_utc, EXCLUDED.weekday)
                        THEN r.enabled_at
                    ELSE EXCLUDED.enabled_at
                END,
                failures     = CASE WHEN EXCLUDED.enabled AND NOT r.enabled THEN 0 ELSE r.failures END,
                updated_at   = EXCLUDED.updated_at,
                version      = r.version + 1
            RETURNING {_COLUMNS}
            """,
            index_id, enabled, frequency, every_hours, run_hour_utc, weekday, mode, now,
        )
    return _row_to_schedule(row)


async def list_enabled() -> list[Schedule]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            f"SELECT {_COLUMNS} FROM reindex_schedules WHERE enabled ORDER BY index_id")
    return [_row_to_schedule(r) for r in rows]


async def claim(index_id: str, slot: int, now: int, version: int) -> str | None:
    """
    Atomically claim the run for ``slot`` (epoch seconds), decided on the copy
    of the schedule at ``version``.

    Returns the schedule's ``mode`` when this caller won, or None when the run
    was already claimed, the schedule was turned off, or it was saved since
    that copy was read (its cadence or mode may differ).
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchval(
            """
            UPDATE reindex_schedules
               SET last_run_at = $3, last_finished_at = NULL,
                   last_status = $4, last_message = ''
             WHERE index_id = $1
               AND enabled
               AND enabled_at < $2
               AND (last_run_at IS NULL OR last_run_at < $2)
               AND version = $5
            RETURNING mode
            """,
            index_id, slot, now, STATUS_RUNNING, version,
        )


async def record_result(index_id: str, status: str, message: str) -> bool:
    """
    Store a run's outcome. An error extends the failure streak (any other
    outcome resets it); reaching ``MAX_FAILURES`` turns the schedule off.
    Returns True when this call paused the schedule.
    """
    failed = status == STATUS_ERROR
    pool = await get_pool()
    async with pool.acquire() as conn:
        paused = await conn.fetchval(
            """
            UPDATE reindex_schedules
               SET last_status = $2, last_message = $3, last_finished_at = $4,
                   failures   = CASE WHEN $5 THEN failures + 1 ELSE 0 END,
                   enabled    = enabled AND NOT ($5 AND failures + 1 >= $6),
                   enabled_at = CASE WHEN $5 AND failures + 1 >= $6 THEN NULL ELSE enabled_at END
             WHERE index_id = $1
            RETURNING $5 AND failures >= $6
            """,
            index_id, status, message[:500], int(time.time()), failed, MAX_FAILURES,
        )
    return bool(paused)
