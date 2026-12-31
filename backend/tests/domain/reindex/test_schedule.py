# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Pure timing rules for scheduled reindex (services/domain/reindex/schedule.py)."""
from __future__ import annotations
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from isp.models import IngestStatus
from isp.services.domain.reindex import schedule as sch
from isp.services.domain.reindex.schedule import Schedule

UTC = timezone.utc
# Wednesday 18 Nov 2026, 13:20 UTC
NOW = datetime(2026, 11, 18, 13, 20, tzinfo=UTC)
LONG_AGO = int(datetime(2026, 11, 1, tzinfo=UTC).timestamp())


def _s(**kw) -> Schedule:
    return Schedule(index_id="i", **{"enabled": True, "enabled_at": LONG_AGO, **kw})


@pytest.mark.parametrize("kw, expected", [
    ({"frequency": "hourly", "every_hours": 1},  datetime(2026, 11, 18, 13, tzinfo=UTC)),
    ({"frequency": "hourly", "every_hours": 6},  datetime(2026, 11, 18, 12, tzinfo=UTC)),
    ({"frequency": "hourly", "every_hours": 8},  datetime(2026, 11, 18, 8, tzinfo=UTC)),
    ({"frequency": "daily", "run_hour_utc": 2},  datetime(2026, 11, 18, 2, tzinfo=UTC)),
    ({"frequency": "daily", "run_hour_utc": 20}, datetime(2026, 11, 17, 20, tzinfo=UTC)),
    ({"frequency": "weekly", "weekday": 2, "run_hour_utc": 2},  datetime(2026, 11, 18, 2, tzinfo=UTC)),   # today
    ({"frequency": "weekly", "weekday": 2, "run_hour_utc": 20}, datetime(2026, 11, 11, 20, tzinfo=UTC)),  # today, later
    ({"frequency": "weekly", "weekday": 0, "run_hour_utc": 2},  datetime(2026, 11, 16, 2, tzinfo=UTC)),   # Monday
    ({"frequency": "weekly", "weekday": 6, "run_hour_utc": 2},  datetime(2026, 11, 15, 2, tzinfo=UTC)),   # Sunday
])
def test_latest_slot(kw, expected):
    assert sch.latest_slot(_s(**kw), NOW) == expected


def test_next_run_is_one_period_after_latest_slot_once_run():
    s = _s(frequency="hourly", every_hours=6, last_run_at=int(datetime(2026, 11, 18, 12, 1, tzinfo=UTC).timestamp()))
    assert not sch.is_due(s, NOW)
    assert sch.next_run_at(s, NOW) == int(datetime(2026, 11, 18, 18, tzinfo=UTC).timestamp())
    w = _s(frequency="weekly", weekday=0, last_run_at=int(datetime(2026, 11, 16, 2, tzinfo=UTC).timestamp()))
    assert sch.next_run_at(w, NOW) == int(datetime(2026, 11, 23, 2, tzinfo=UTC).timestamp())


def test_due_when_slot_not_yet_run_and_reports_overdue_slot():
    s = _s(frequency="daily", run_hour_utc=2, last_run_at=int(datetime(2026, 11, 17, 2, tzinfo=UTC).timestamp()))
    assert sch.is_due(s, NOW)
    assert sch.next_run_at(s, NOW) == int(datetime(2026, 11, 18, 2, tzinfo=UTC).timestamp())


def test_turning_on_waits_for_next_slot():
    s = _s(frequency="daily", run_hour_utc=2, enabled_at=int(NOW.timestamp()))
    assert not sch.is_due(s, NOW)


def test_missed_slots_collapse_into_one_run():
    s = _s(frequency="hourly", every_hours=1, last_run_at=int(datetime(2026, 11, 18, 3, tzinfo=UTC).timestamp()))
    assert sch.is_due(s, NOW)
    s.last_run_at = int(NOW.timestamp())
    assert not sch.is_due(s, NOW)


def test_disabled_is_never_due():
    s = _s(enabled=False)
    assert not sch.is_due(s, NOW) and sch.next_run_at(s, NOW) is None


def _meta(connectors, external=False):
    return SimpleNamespace(connectors=connectors, is_external=external)


def test_schedulable_only_with_saved_connector():
    assert sch.unschedulable_reason(_meta([]), "rebuild")
    assert sch.unschedulable_reason(_meta([{"type": "mystery"}]), "rebuild")
    assert sch.unschedulable_reason(_meta([{"type": "sitemap", "url": "u"}]), "refresh") is None
    assert sch.saved_connector(_meta([{"type": "rest", "url": "u"}])) == {"type": "rest", "url": "u"}


def test_s3_connector_is_schedulable():
    s3 = {"type": "s3", "bucket": "b"}
    for mode in ("refresh", "rebuild"):
        assert sch.unschedulable_reason(_meta([s3]), mode) is None
    assert sch.saved_connector(_meta([s3])) == s3


def test_external_indexes_rebuild_only():
    m = _meta([{"type": "rest"}], external=True)
    assert sch.unschedulable_reason(m, "rebuild") is None
    assert sch.unschedulable_reason(m, "refresh")


def test_describe_result():
    assert sch.describe_result(IngestStatus(index_id="i", state="done", indexed=12)) == (
        sch.STATUS_DONE, "12 documents indexed")
    assert sch.describe_result(IngestStatus(index_id="i", state="error", error="401")) == (sch.STATUS_ERROR, "401")
    assert sch.describe_result(IngestStatus(index_id="i", state="running"))[0] == sch.STATUS_ERROR


def test_api_body_validation():
    from pydantic import ValidationError
    from isp.routers.reindex_schedule import ReindexScheduleUpdate
    assert ReindexScheduleUpdate(enabled=True, frequency="hourly", every_hours=4).every_hours == 4
    for bad in ({"every_hours": 5}, {"run_hour_utc": 24}, {"weekday": 7}, {"mode": "wipe"}, {"frequency": "monthly"}):
        with pytest.raises(ValidationError):
            ReindexScheduleUpdate(enabled=True, **bad)
