<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->

<script lang="ts">
  /** PDP tab of an index: which fields the public product API returns. */
  import { onMount } from 'svelte';
  import { ApiError } from '../../../lib/http';
  import { pdpRepository } from '../PdpRepository';
  import { isDirty, toBody } from '../pdp.helpers';
  import type { PdpFieldRow, PdpState } from '../types';
  import PdpSettingsCard from './PdpSettingsCard.svelte';
  import PdpFieldTable from './PdpFieldTable.svelte';
  import PdpResponsePreview from './PdpResponsePreview.svelte';

  export let indexId: string;

  let loading = true;
  let saving = false;
  let error = '';
  let saveMsg = '';
  let version = 0;

  let enabled = false;
  let rows: PdpFieldRow[] = [];
  let sampleId = '';
  let saved: PdpState = { enabled: false, fields: [], sample_id: '' };

  $: dirty = isDirty(enabled, rows, saved.enabled, saved.fields);
  $: if (dirty) saveMsg = '';

  function apply(state: PdpState): void {
    saved = state;
    enabled = state.enabled;
    rows = state.fields.map(f => ({ ...f }));
    sampleId = state.sample_id;
  }

  function messageOf(e: unknown): string {
    return e instanceof ApiError ? e.messages.join(' ') : 'Something went wrong. Try again.';
  }

  onMount(async () => {
    try {
      apply(await pdpRepository.getConfig(indexId));
    } catch (e) {
      error = messageOf(e);
    } finally {
      loading = false;
    }
  });

  async function save(): Promise<void> {
    saving = true;
    error = '';
    try {
      apply(await pdpRepository.saveConfig(indexId, toBody(enabled, rows)));
      saveMsg = 'Saved';
      version += 1;
    } catch (e) {
      error = messageOf(e);
    } finally {
      saving = false;
    }
  }

  function discard(): void {
    apply(saved);
  }
</script>

<div class="pdp-tab">
  {#if loading}
    <p class="loading">Loading…</p>
  {:else}
    {#if error}<div class="alert-error" role="alert">{error}</div>{/if}
    <div class="layout">
      <div class="main">
        <PdpSettingsCard bind:enabled {indexId} {sampleId} />
        <PdpFieldTable bind:rows disabled={saving} />
        <div class="save-row">
          {#if saveMsg}<span class="save-msg">{saveMsg}</span>{/if}
          <button type="button" class="ghost" disabled={!dirty || saving} on:click={discard}>Discard</button>
          <button type="button" class="save-btn" disabled={!dirty || saving} on:click={save}>
            {saving ? 'Saving…' : 'Save PDP settings'}
          </button>
        </div>
      </div>
      <aside class="side">
        <PdpResponsePreview {indexId} docId={sampleId} enabled={saved.enabled} {version} />
      </aside>
    </div>
  {/if}
</div>

<style>
  .pdp-tab { display: flex; flex-direction: column; gap: 16px; }
  .layout { display: flex; flex-wrap: wrap; gap: 20px; align-items: flex-start; }
  .main { flex: 999 1 560px; min-width: 0; display: flex; flex-direction: column; gap: 16px; }
  .side { flex: 1 1 320px; min-width: 0; }
  .loading { color: var(--text-5); font-size: 13px; }
  .alert-error {
    background: rgba(220,50,50,.08); border: 1px solid rgba(220,50,50,.3);
    color: #f87171; border-radius: 6px; padding: 10px 14px; font-size: 13px;
  }
  .save-row { display: flex; align-items: center; justify-content: flex-end; gap: 10px; }
  .save-msg { font-size: 12px; color: var(--text-5); }
  .ghost {
    background: none; border: 1px solid var(--border-2); border-radius: 6px; color: var(--text-3);
    padding: 7px 14px; font-size: 13px; cursor: pointer;
  }
  .save-btn {
    background: var(--accent); color: #fff; border: none; border-radius: 6px;
    padding: 7px 16px; font-size: 13px; font-weight: 500; cursor: pointer;
  }
  .ghost:disabled, .save-btn:disabled { opacity: 0.5; cursor: default; }
</style>
