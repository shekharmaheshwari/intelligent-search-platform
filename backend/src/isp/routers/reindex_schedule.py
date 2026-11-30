# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Scheduled reindex for an index's saved connector (Connector tab).

GET /v1/indexes/{idx_id}/reindex-schedule
PUT /v1/indexes/{idx_id}/reindex-schedule

Runs are executed by services/domain/reindex/scheduler.py with the index's
*saved* connector config; see services/domain/reindex/schedule.py for timing.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from isp.services.domain.reindex import schedule, schedule_store

router = APIRouter(prefix="/indexes", tags=["indexes"])


class ReindexScheduleUpdate(BaseModel):
    enabled:      bool
    frequency:    Literal["hourly", "daily", "weekly"] = "daily"
    every_hours:  int = Field(default=6, description=f"Hourly only; one of {schedule.HOURLY_STEPS}")
    run_hour_utc: int = Field(default=2, ge=0, le=23, description="Daily/weekly: hour of day (UTC)")
    weekday:      int = Field(default=0, ge=0, le=6, description="Weekly: 0 = Monday … 6 = Sunday")
    mode:         Literal["rebuild", "refresh"] = "rebuild"

    @field_validator("every_hours")
    @classmethod
    def _divides_day(cls, v: int) -> int:
        if v not in schedule.HOURLY_STEPS:
            raise ValueError(f"every_hours must be one of {schedule.HOURLY_STEPS}")
        return v


async def _meta(idx_id: str):
    from isp.routers.indexes import _resolve_index
    meta = await _resolve_index(idx_id)
    if not meta:
        raise HTTPException(404, "Index not found")
    return meta


def _view(s: schedule.Schedule) -> dict:
    return schedule.to_dict(s, datetime.now(timezone.utc))


@router.get("/{idx_id}/reindex-schedule", summary="Get the scheduled reindex for an index")
async def get_reindex_schedule(idx_id: str):
    """The schedule plus ``next_run_at`` and the last run's outcome (a disabled default if never saved)."""
    meta = await _meta(idx_id)
    return _view(await schedule_store.get_schedule(meta.id))


@router.put("/{idx_id}/reindex-schedule", summary="Set the scheduled reindex for an index")
async def put_reindex_schedule(idx_id: str, body: ReindexScheduleUpdate):
    """
    Turn scheduled reindexing on or off and set its timing and mode.

    Runs use the connector config as last saved. Changes take effect from the
    next slot; turning the schedule on does not run immediately.
    """
    meta = await _meta(idx_id)
    if body.enabled:
        reason = schedule.unschedulable_reason(meta, body.mode)
        if reason:
            raise HTTPException(422, reason)
    s = await schedule_store.save_schedule(meta.id, **body.model_dump())
    return _view(s)
