<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Scheduled reindex card, shown under the connector form on the Connector tab.
  Runs use the connector config as last *saved*; this card never edits it.
-->

<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { api } from '../../lib/api';
  import type { ReindexSchedule } from '../../lib/types';
  import { hourOptions, relativeTime, nextRunText, STATUS_POLL_MS, createLatestGate } from './LearningTab.helpers';
  import {
    HOURLY_STEPS, WEEKDAYS, type ReindexForm, toForm, isDirty, formAfterRefresh,
    cadenceText, statusLabel, isAutoPaused, saveErrorMessage,
  } from './ReindexScheduleCard.helpers';

  export let indexId: string;
  export let isExternal = false;

  const hours = hourOptions(new Date().getTimezoneOffset());
  const gate = createLatestGate();

  let loaded: ReindexSchedule | null = null;
  let form: ReindexForm = { enabled: false, frequency: 'daily', every_hours: 6, run_hour_utc: 2, weekday: 0, mode: 'rebuild' };
  let loading = true;
  let saving = false;
  let error = '';
  let saveMsg = '';
  let now = Date.now();

  $: dirty = !!loaded && isDirty(form, loaded);
  $: status = statusLabel(loaded?.last_status ?? '');
  $: paused = !!loaded && isAutoPaused(loaded);
  $: if (isExternal && form.mode === 'refresh') form.mode = 'rebuild';

  function apply(s: ReindexSchedule): void {
    loaded = s;
    form = toForm(s);
    now = Date.now();
  }

  /** Background status refresh; never overwrites unsaved edits, ignores transient errors. */
  async function refresh(): Promise<void> {
    if (!loaded || saving) return;
    const token = gate.begin();
    try {
      const fresh = await api.getReindexSchedule(indexId);
      if (!gate.isLatest(token) || !loaded) return;
      form = formAfterRefresh(form, loaded, fresh);
      loaded = fresh;
    } catch { /* keep the last known status */ }
    now = Date.now();
  }

  let poll: ReturnType<typeof setInterval> | undefined;
  let destroyed = false;
  const onVisibility = () => { if (!destroyed && document.visibilityState === 'visible') refresh(); };

  onMount(async () => {
    const token = gate.begin();
    try {
      const s = await api.getReindexSchedule(indexId);
      if (gate.isLatest(token) && !destroyed) apply(s);
    } catch (e) {
      error = String(e);
    } finally {
      loading = false;
    }
    if (destroyed) return;
    poll = setInterval(() => { if (document.visibilityState === 'visible') refresh(); }, STATUS_POLL_MS);
    document.addEventListener('visibilitychange', onVisibility);
  });

  onDestroy(() => {
    destroyed = true;
    if (poll) clearInterval(poll);
    if (typeof document !== 'undefined') document.removeEventListener('visibilitychange', onVisibility);
  });

  async function save(): Promise<void> {
    saving = true; error = ''; saveMsg = '';
    const token = gate.begin();
    try {
      const s = await api.saveReindexSchedule(indexId, form);
      if (gate.isLatest(token)) apply(s);
      saveMsg = 'Saved';
      setTimeout(() => (saveMsg = ''), 2000);
    } catch (e) {
      error = saveErrorMessage(e);
    } finally {
      saving = false;
    }
  }
</script>

<section class="card">
  <div class="row">
    <div class="row-text">
      <span class="title">Scheduled reindex</span>
      <span class="sub">Uses the connector settings as last <strong>saved</strong> — click “Save connector” first after editing them.</span>
    </div>
    <label class="toggle" title={form.enabled ? 'Enabled' : 'Disabled'}>
      <input type="checkbox" bind:checked={form.enabled} aria-label="Scheduled reindex" disabled={loading} />
      <span class="toggle-track"></span>
    </label>
  </div>

  {#if error}<div class="alert-error">{error}</div>{/if}

  {#if loading}
    <p class="muted small">Loading…</p>
  {:else if loaded}
    <div class="fields" class:fields-off={!form.enabled}>
      <label class="field">
        <span class="field-label">Frequency</span>
        <select class="select" bind:value={form.frequency}>
          <option value="hourly">Every N hours</option>
          <option value="daily">Daily</option>
          <option value="weekly">Weekly</option>
        </select>
      </label>

      {#if form.frequency === 'hourly'}
        <label class="field">
          <span class="field-label">Every</span>
          <select class="select" bind:value={form.every_hours}>
            {#each HOURLY_STEPS as h}<option value={h}>{h} {h === 1 ? 'hour' : 'hours'}</option>{/each}
          </select>
        </label>
      {:else}
        {#if form.frequency === 'weekly'}
          <label class="field">
            <span class="field-label">On</span>
            <select class="select" bind:value={form.weekday}>
              {#each WEEKDAYS as d, i}<option value={i}>{d}</option>{/each}
            </select>
          </label>
        {/if}
        <label class="field">
          <span class="field-label">At</span>
          <select class="select" bind:value={form.run_hour_utc}>
            {#each hours as h}<option value={h.value}>{h.label}</option>{/each}
          </select>
        </label>
      {/if}
    </div>

    <fieldset class="modes" class:fields-off={!form.enabled}>
      <legend class="field-label">Mode</legend>
      <label class="mode">
        <input type="radio" bind:group={form.mode} value="rebuild" />
        <span><strong>Rebuild</strong> — re-fetch everything and remove items the source no longer has</span>
      </label>
      <label class="mode" class:disabled={isExternal}>
        <input type="radio" bind:group={form.mode} value="refresh" disabled={isExternal} />
        <span><strong>Refresh</strong> — add and update only, never delete{isExternal ? ' (not available for external indexes)' : ''}</span>
      </label>
    </fieldset>

    <dl class="status">
      <dt>Next run</dt>
      <dd>{loaded.enabled ? `${nextRunText(loaded.next_run_at, now)} · ${cadenceText(loaded)}` : 'Not scheduled'}</dd>
      <dt>Last run</dt>
      <dd>
        <span class="pill tone-{status.tone}">{status.label}</span>
        {#if loaded.last_run_at}<span class="muted">{relativeTime(loaded.last_run_at, now)}</span>{/if}
        {#if loaded.last_message}<span class="muted">· {loaded.last_message}</span>{/if}
      </dd>
    </dl>
    {#if paused}
      <p class="warn small">Paused after {loaded.failures} failed runs in a row. Fix the connector, then turn the schedule back on.</p>
    {/if}
    {#if dirty}<p class="muted small">Unsaved changes. Status reflects the saved schedule.</p>{/if}

    <div class="actions">
      <button class="save-btn" on:click={save} disabled={saving || !dirty}>
        {saving ? 'Saving…' : saveMsg ? '✓ Saved' : 'Save schedule'}
      </button>
    </div>
  {/if}
</section>

<style>
  .card {
    display: flex; flex-direction: column; gap: 14px; padding: 16px 18px;
    background: var(--bg-2); border: 1px solid var(--border); border-radius: 8px;
  }
  .row { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
  .row-text { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
  .title { font-size: 14px; font-weight: 600; color: var(--text-2); }
  .sub { font-size: 12px; color: var(--text-5); line-height: 1.4; }
  .sub strong { color: var(--text-4); }

  .fields { display: flex; gap: 20px; flex-wrap: wrap; transition: opacity 0.15s; }
  .fields-off { opacity: 0.55; }
  .field { display: flex; flex-direction: column; gap: 6px; }
  .field-label { font-size: 11px; font-weight: 600; color: var(--text-4); text-transform: uppercase; letter-spacing: 0.04em; padding: 0; }
  .select {
    background: var(--bg); border: 1px solid var(--border-2); border-radius: 5px;
    padding: 5px 8px; font-size: 13px; color: var(--text);
  }
  .select:focus { outline: none; border-color: var(--accent); }

  .modes { border: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; transition: opacity 0.15s; }
  .mode { display: flex; gap: 8px; align-items: baseline; font-size: 13px; color: var(--text-3); cursor: pointer; }
  .mode strong { color: var(--text-2); }
  .mode.disabled { opacity: 0.5; cursor: default; }

  .status { display: grid; grid-template-columns: max-content 1fr; gap: 8px 16px; margin: 0; font-size: 13px; }
  .status dt { color: var(--text-4); }
  .status dd { margin: 0; color: var(--text-2); display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }

  .pill { font-size: 11px; font-weight: 600; padding: 2px 8px; border-radius: 10px; background: rgba(100,100,100,.12); color: var(--text-4); }
  .tone-ok    { background: rgba(34,197,94,.12);  color: #16a34a; }
  .tone-warn  { background: rgba(234,179,8,.14);  color: #b45309; }
  .tone-error { background: rgba(220,50,50,.12);  color: #dc2626; }

  .muted { color: var(--text-5); }
  .warn { color: #b45309; }
  .small { font-size: 12px; margin: 0; }
  .alert-error {
    background: rgba(220,50,50,.08); border: 1px solid rgba(220,50,50,.3);
    color: #f87171; border-radius: 6px; padding: 10px 14px; font-size: 13px;
  }

  .actions { display: flex; justify-content: flex-end; }
  .save-btn {
    background: var(--accent); color: #fff; border: none; border-radius: 6px;
    padding: 8px 18px; font-size: 13px; font-weight: 600; cursor: pointer;
  }
  .save-btn:hover:not(:disabled) { opacity: 0.88; }
  .save-btn:disabled { opacity: 0.5; cursor: default; }

  .toggle { position: relative; display: inline-flex; cursor: pointer; flex-shrink: 0; }
  .toggle input { opacity: 0; width: 0; height: 0; position: absolute; }
  .toggle-track { width: 32px; height: 18px; background: var(--border); border-radius: 9px; transition: background 0.15s; position: relative; }
  .toggle-track::after {
    content: ''; position: absolute; top: 3px; left: 3px; width: 12px; height: 12px;
    background: #fff; border-radius: 50%; transition: transform 0.15s;
  }
  .toggle input:checked + .toggle-track { background: var(--accent); }
  .toggle input:checked + .toggle-track::after { transform: translateX(14px); }
  .toggle input:focus-visible + .toggle-track { outline: 2px solid var(--accent); outline-offset: 2px; }

  @media (max-width: 600px) { .row { flex-direction: column; align-items: stretch; } }
</style>
