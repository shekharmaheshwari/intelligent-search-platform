// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

/**
 * Pure helpers for ReindexScheduleCard.svelte. Time formatting and the
 * latest-request gate are shared with the Learning tab (LearningTab.helpers).
 */
import type { ReindexRunStatus, ReindexSchedule, ReindexScheduleUpdate } from '../../lib/types';

export const HOURLY_STEPS = [1, 2, 3, 4, 6, 8, 12] as const;   // divisors of 24, as the backend requires
export const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

/** The editable part of a schedule (same shape as the PUT body). */
export type ReindexForm = ReindexScheduleUpdate;

export function toForm(s: ReindexSchedule): ReindexForm {
  const { enabled, frequency, every_hours, run_hour_utc, weekday, mode } = s;
  return { enabled, frequency, every_hours, run_hour_utc, weekday, mode };
}

const KEYS: (keyof ReindexForm)[] = ['enabled', 'frequency', 'every_hours', 'run_hour_utc', 'weekday', 'mode'];

export function isDirty(form: ReindexForm, saved: ReindexSchedule): boolean {
  return KEYS.some(k => form[k] !== saved[k]);
}

/** After a background refresh: adopt the server's values only when there are no unsaved edits. */
export function formAfterRefresh(form: ReindexForm, prev: ReindexSchedule, fresh: ReindexSchedule): ReindexForm {
  return isDirty(form, prev) ? form : toForm(fresh);
}

/** "every 6 hours", "daily at 02:00 UTC", "every Monday at 02:00 UTC". */
export function cadenceText(f: Pick<ReindexForm, 'frequency' | 'every_hours' | 'run_hour_utc' | 'weekday'>): string {
  const at = `${String(f.run_hour_utc).padStart(2, '0')}:00 UTC`;
  if (f.frequency === 'hourly') return f.every_hours === 1 ? 'every hour' : `every ${f.every_hours} hours`;
  if (f.frequency === 'weekly') return `every ${WEEKDAYS[f.weekday] ?? '—'} at ${at}`;
  return `daily at ${at}`;
}

export function statusLabel(status: ReindexRunStatus): { label: string; tone: 'ok' | 'warn' | 'error' | 'muted' } {
  switch (status) {
    case 'done':    return { label: 'Done', tone: 'ok' };
    case 'skipped': return { label: 'Skipped', tone: 'warn' };
    case 'error':   return { label: 'Failed', tone: 'error' };
    case 'running': return { label: 'Running', tone: 'muted' };
    case 'interrupted': return { label: 'Interrupted', tone: 'warn' };
    default:        return { label: 'Never run', tone: 'muted' };
  }
}

/** True when the backend turned the schedule off after too many failed runs in a row. */
export function isAutoPaused(s: ReindexSchedule): boolean {
  return !s.enabled && s.last_status === 'error' && s.failures >= s.max_failures;
}

/** Save error text: the server's ``detail`` reason when present (``422 {"detail": "..."}``), else the raw error. */
export function saveErrorMessage(err: unknown): string {
  const s = String(err);
  const detail = /"detail"\s*:\s*"([^"]+)"/.exec(s);
  return detail ? detail[1] : s;
}
