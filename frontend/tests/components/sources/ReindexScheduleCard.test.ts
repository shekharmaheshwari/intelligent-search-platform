// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, fireEvent } from '@testing-library/svelte';
import type { ReindexSchedule } from '../../../src/lib/types';
import {
  cadenceText, isDirty, formAfterRefresh, toForm, statusLabel, isAutoPaused, saveErrorMessage,
} from '../../../src/components/sources/ReindexScheduleCard.helpers';

const getSchedule = vi.fn();
const saveSchedule = vi.fn();
vi.mock('../../../src/lib/api', () => ({
  api: {
    getReindexSchedule: (...a: unknown[]) => getSchedule(...a),
    saveReindexSchedule: (...a: unknown[]) => saveSchedule(...a),
  },
}));

import ReindexScheduleCard from '../../../src/components/sources/ReindexScheduleCard.svelte';

const flush = () => new Promise(r => setTimeout(r, 0));

const base: ReindexSchedule = {
  index_id: 'idx', enabled: false, frequency: 'daily', every_hours: 6, run_hour_utc: 2, weekday: 0,
  mode: 'rebuild', enabled_at: null, last_run_at: null, last_finished_at: null,
  last_status: '', last_message: '', failures: 0, max_failures: 3, next_run_at: null,
};

describe('ReindexScheduleCard helpers', () => {
  it('describes the cadence', () => {
    expect(cadenceText({ ...base, frequency: 'hourly', every_hours: 1 })).toBe('every hour');
    expect(cadenceText({ ...base, frequency: 'hourly', every_hours: 6 })).toBe('every 6 hours');
    expect(cadenceText({ ...base, frequency: 'daily', run_hour_utc: 2 })).toBe('daily at 02:00 UTC');
    expect(cadenceText({ ...base, frequency: 'weekly', weekday: 6, run_hour_utc: 14 })).toBe('every Sunday at 14:00 UTC');
  });

  it('tracks unsaved edits and keeps them across refreshes', () => {
    const edited = { ...toForm(base), mode: 'refresh' as const };
    expect(isDirty(toForm(base), base)).toBe(false);
    expect(isDirty(edited, base)).toBe(true);
    const fresh = { ...base, enabled: true };
    expect(formAfterRefresh(edited, base, fresh)).toEqual(edited);
    expect(formAfterRefresh(toForm(base), base, fresh)).toEqual(toForm(fresh));
  });

  it('labels status and detects an auto-pause', () => {
    expect(statusLabel('done').tone).toBe('ok');
    expect(statusLabel('').label).toBe('Never run');
    expect(statusLabel('interrupted')).toEqual({ label: 'Interrupted', tone: 'warn' });
    expect(isAutoPaused({ ...base, last_status: 'error', failures: 3 })).toBe(true);
    expect(isAutoPaused({ ...base, enabled: true, last_status: 'error', failures: 3 })).toBe(false);
    expect(isAutoPaused({ ...base, last_status: 'error', failures: 1 })).toBe(false);
  });

  it('extracts the server reason from a save error', () => {
    expect(saveErrorMessage(new Error('422 {"detail":"No saved connector."}'))).toBe('No saved connector.');
    expect(saveErrorMessage(new Error('500 boom'))).toBe('Error: 500 boom');
  });
});

describe('ReindexScheduleCard', () => {
  beforeEach(() => { getSchedule.mockReset(); saveSchedule.mockReset(); });
  afterEach(() => vi.restoreAllMocks());

  it('saves the edited schedule', async () => {
    getSchedule.mockResolvedValue(base);
    saveSchedule.mockImplementation(async (_id, body) => ({ ...base, ...body, next_run_at: 1 }));
    const { getByLabelText, getByText } = render(ReindexScheduleCard, { indexId: 'idx' });
    await flush();

    await fireEvent.click(getByLabelText('Scheduled reindex'));
    await fireEvent.click(getByText('Save schedule'));
    await flush();

    expect(saveSchedule).toHaveBeenCalledWith('idx', expect.objectContaining({ enabled: true, mode: 'rebuild' }));
  });

  it('shows the server reason when saving is rejected', async () => {
    getSchedule.mockResolvedValue(base);
    saveSchedule.mockRejectedValue(new Error('422 {"detail":"This index has no saved connector to reindex from."}'));
    const { getByLabelText, getByText, findByText } = render(ReindexScheduleCard, { indexId: 'idx' });
    await flush();
    await fireEvent.click(getByLabelText('Scheduled reindex'));
    await fireEvent.click(getByText('Save schedule'));
    expect(await findByText('This index has no saved connector to reindex from.')).toBeTruthy();
  });

  it('disables refresh mode for external indexes', async () => {
    getSchedule.mockResolvedValue(base);
    const { container } = render(ReindexScheduleCard, { indexId: 'idx', isExternal: true });
    await flush();
    const refresh = container.querySelector('input[value="refresh"]') as HTMLInputElement;
    expect(refresh.disabled).toBe(true);
  });

  it('explains an auto-pause', async () => {
    getSchedule.mockResolvedValue({ ...base, last_status: 'error', last_message: 'HTTP 403', failures: 3 });
    const { findByText } = render(ReindexScheduleCard, { indexId: 'idx' });
    expect(await findByText(/Paused after 3 failed runs/)).toBeTruthy();
  });
});
