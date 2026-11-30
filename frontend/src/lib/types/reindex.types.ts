// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

export type ReindexFrequency = 'hourly' | 'daily' | 'weekly';
export type ReindexMode = 'rebuild' | 'refresh';
/** Last outcome of a scheduled reindex ('' when it has never run). */
/** ``interrupted``: the API shut down mid-run (not counted as a failure). */
export type ReindexRunStatus = '' | 'running' | 'done' | 'skipped' | 'error' | 'interrupted';

/** PUT /v1/indexes/{id}/reindex-schedule body. */
export interface ReindexScheduleUpdate {
  enabled:      boolean;
  frequency:    ReindexFrequency;
  every_hours:  number;   // hourly only: 1, 2, 3, 4, 6, 8 or 12
  run_hour_utc: number;   // daily / weekly
  weekday:      number;   // weekly: 0 = Monday … 6 = Sunday
  mode:         ReindexMode;
}

/** GET/PUT /v1/indexes/{id}/reindex-schedule response. Times are epoch seconds. */
export interface ReindexSchedule extends ReindexScheduleUpdate {
  index_id:         string;
  enabled_at:       number | null;
  last_run_at:      number | null;
  last_finished_at: number | null;
  last_status:      ReindexRunStatus;
  last_message:     string;
  failures:         number;
  max_failures:     number;
  next_run_at:      number | null;
}
