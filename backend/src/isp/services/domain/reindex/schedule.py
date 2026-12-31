# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Per-index scheduled reindex: when a run is due.

Pure functions only, with no I/O. ``schedule_store`` persists schedules and
``scheduler`` runs the background loop that acts on them.

Semantics
---------
A schedule fires at *slots* (UTC):

* ``hourly``  every ``every_hours`` hours, aligned to midnight
  (``every_hours`` divides 24, so the cadence never drifts across days);
* ``daily``   at ``run_hour_utc``:00;
* ``weekly``  on ``weekday`` (0 = Monday) at ``run_hour_utc``:00.

A run is due when the most recent slot is after ``enabled_at`` (turning a
schedule on, or changing its timing, starts from the next slot, never
immediately) and hasn't been run yet. Missed slots (API down) collapse into
one catch-up run, since every run fetches the source's current state anyway.

``mode`` picks the job: ``rebuild`` re-fetches everything and drops items
the source no longer has; ``refresh`` only adds and updates.

After ``MAX_FAILURES`` failed runs in a row the store turns the schedule off,
so a broken source isn't hit forever. A skipped run (the index was already
ingesting) is not a failure.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone

FREQUENCIES = ("hourly", "daily", "weekly")
HOURLY_STEPS = (1, 2, 3, 4, 6, 8, 12)        # divisors of 24
MODES = ("rebuild", "refresh")
CONNECTOR_TYPES = ("rest", "sitemap", "gsheet", "json_file", "shopify", "s3")
MAX_FAILURES = 3

# last_status values
STATUS_RUNNING = "running"
STATUS_DONE = "done"
STATUS_SKIPPED = "skipped"
STATUS_ERROR = "error"
# The API shut down mid-run. Not a failure: it doesn't count towards pausing.
STATUS_INTERRUPTED = "interrupted"

# Fields whose change moves the schedule to a new slot grid (resets enabled_at).
TIMING_FIELDS = ("frequency", "every_hours", "run_hour_utc", "weekday")


@dataclass
class Schedule:
    index_id: str
    enabled: bool = False
    frequency: str = "daily"
    every_hours: int = 6
    run_hour_utc: int = 2
    weekday: int = 0
    mode: str = "rebuild"
    enabled_at: int | None = None        # epoch seconds; None while disabled
    last_run_at: int | None = None       # epoch seconds a run was claimed
    last_finished_at: int | None = None
    last_status: str = ""
    last_message: str = ""
    failures: int = 0                    # failed runs in a row
    version: int = 0                     # bumped on every save (see schedule_store.claim)


def period(s: Schedule) -> timedelta:
    if s.frequency == "hourly":
        return timedelta(hours=s.every_hours)
    return timedelta(days=7 if s.frequency == "weekly" else 1)


def latest_slot(s: Schedule, now: datetime) -> datetime:
    """The most recent slot at or before ``now``."""
    now = now.astimezone(timezone.utc)
    hour = now.replace(minute=0, second=0, microsecond=0)
    if s.frequency == "hourly":
        return hour - timedelta(hours=hour.hour % s.every_hours)
    slot = hour.replace(hour=s.run_hour_utc)
    if s.frequency == "weekly":
        slot -= timedelta(days=(slot.weekday() - s.weekday) % 7)
    return slot if slot <= now else slot - period(s)


def is_due(s: Schedule, now: datetime) -> bool:
    if not s.enabled or s.enabled_at is None:
        return False
    slot = latest_slot(s, now).timestamp()
    return slot > s.enabled_at and (s.last_run_at is None or s.last_run_at < slot)


def next_run_at(s: Schedule, now: datetime) -> int | None:
    """Epoch seconds of the next run (the overdue slot when one is due), or None when off."""
    if not s.enabled:
        return None
    slot = latest_slot(s, now)
    return int((slot if is_due(s, now) else slot + period(s)).timestamp())


def to_dict(s: Schedule, now: datetime) -> dict:
    """API representation: stored fields plus ``next_run_at`` and ``max_failures``."""
    return {**asdict(s), "next_run_at": next_run_at(s, now), "max_failures": MAX_FAILURES}


def saved_connector(meta) -> dict | None:
    """The connector config a scheduled run uses: the index's saved one, if runnable."""
    conns = getattr(meta, "connectors", None) or []
    if not conns or conns[0].get("type") not in CONNECTOR_TYPES:
        return None
    return conns[0]


def unschedulable_reason(meta, mode: str) -> str | None:
    """Why this index can't be scheduled in ``mode``, or None when it can."""
    if saved_connector(meta) is None:
        return "This index has no saved connector to reindex from."
    if mode == "refresh" and getattr(meta, "is_external", False):
        return "External indexes support scheduled rebuilds only."
    return None


def describe_result(status) -> tuple[str, str]:
    """Map the index's ingest status after a run to ``(last_status, last_message)``."""
    if status.state == "done":
        return STATUS_DONE, f"{status.indexed} documents indexed"
    if status.state == "error":
        return STATUS_ERROR, status.error or "Run failed"
    return STATUS_ERROR, f"Run ended in state '{status.state}'"
