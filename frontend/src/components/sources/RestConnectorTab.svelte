<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Connector tab for a REST index: edit and save the request, authentication and
  field names. Uses the Rebuild panel's request and auth fields.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import { indexService } from '../../lib/services/indexes/IndexService';
  import type { ConnectorConfig } from '../../lib/types';
  import RestRequestFields from './RestRequestFields.svelte';
  import CurlPasteField from './CurlPasteField.svelte';
  import RestAuthFields from './RestAuthFields.svelte';
  import { buildRestConfig, initRestForm, validateRestForm } from './RestConnectorTab.helpers';

  export let indexId: string;
  export let connector: Record<string, unknown> = {};

  const dispatch = createEventDispatcher<{ saved: ConnectorConfig[] }>();

  let form = initRestForm(connector);
  let authError = '';
  let saving = false;
  let err    = '';
  let saved  = false;

  $: fieldMap = Object.entries((connector.field_map ?? {}) as Record<string, string>);

  async function save() {
    err = authError || validateRestForm(form);
    if (err) return;
    saving = true; saved = false;
    try {
      const meta = await indexService.saveRestConnector(indexId, buildRestConfig(form));
      const stored = meta.connectors.find((c) => c.type === 'rest');
      if (stored) { connector = stored as Record<string, unknown>; form = initRestForm(connector); }
      dispatch('saved', meta.connectors);   // parent keeps the new config
      saved = true;
      setTimeout(() => { saved = false; }, 2000);
    } catch (e) {
      err = String(e);
    } finally {
      saving = false;
    }
  }
</script>

<div class="setting-card">
  <CurlPasteField bind:url={form.url} bind:method={form.method} bind:headersRaw={form.headersRaw} bind:body={form.body} />
  <RestRequestFields bind:url={form.url} bind:method={form.method} bind:headersRaw={form.headersRaw} bind:body={form.body} />
  <RestAuthFields bind:auth={form.auth} bind:error={authError} disabled={saving} />

  <span class="section-label">Response</span>
  <label class="field">
    Result path <span class="hint-inline">(dot path to the list of items, e.g. data.products — empty if the response is the list)</span>
    <input bind:value={form.result_path} placeholder="data.items" />
  </label>
  <div class="grid2">
    <label class="field">ID field <span class="req">*</span><input bind:value={form.id_field} /></label>
    <label class="field">Title field<input bind:value={form.title_field} /></label>
    <label class="field">Content field<input bind:value={form.content_field} /></label>
    <label class="field">URL field<input bind:value={form.url_field} /></label>
  </div>

  {#if fieldMap.length > 0}
    <div>
      <span class="field-label">Field renames <span class="hint-inline">(edit on the Mapping tab)</span></span>
      <div class="field-map">
        {#each fieldMap as [key, value]}
          <span class="mono">{key}</span><span class="arrow">→</span><span class="mono">{value}</span>
        {/each}
      </div>
    </div>
  {/if}

  {#if err}<p class="err">{err}</p>{/if}
  <div class="actions">
    <span class="hint">Saving doesn't fetch data — use Rebuild or a scheduled reindex for that.</span>
    <button class="btn-save" on:click={save} disabled={saving}>
      {saving ? 'Saving…' : saved ? '✓ Saved' : 'Save connector'}
    </button>
  </div>
</div>

<style>
  .setting-card {
    background: var(--bg); border: 1px solid var(--border); border-radius: 10px; padding: 16px 18px;
    display: flex; flex-direction: column; gap: 11px;
  }
  .section-label { font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.6px; color: var(--text-6); margin-top: 2px; }
  .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .field { display: flex; flex-direction: column; gap: 5px; font-size: 12px; color: var(--text-4); }
  .field input {
    background: var(--bg); border: 1px solid var(--border); border-radius: 6px; padding: 7px 10px;
    color: var(--text-2); font-size: 12px; font-family: 'SF Mono', monospace;
  }
  .field input:focus { outline: none; border-color: var(--accent); }
  .field-label { font-size: 12px; color: var(--text-4); }
  .hint-inline { font-size: 10px; color: var(--text-5); font-weight: 400; }
  .req { color: var(--danger-text); }
  .mono { font-family: monospace; font-size: 12px; color: var(--text-3); }
  .field-map { display: grid; grid-template-columns: auto 16px auto; gap: 4px 8px; margin-top: 6px; align-items: center; justify-content: start; }
  .arrow { color: var(--text-5); font-size: 12px; }
  .actions { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding-top: 4px; }
  .hint { font-size: 11px; color: var(--text-5); }
  .btn-save {
    background: var(--accent); border: none; border-radius: 6px;
    color: #fff; font-size: 12px; font-weight: 600; padding: 6px 18px; cursor: pointer;
  }
  .btn-save:hover:not(:disabled) { background: var(--accent-hover); }
  .btn-save:disabled { opacity: 0.4; cursor: not-allowed; }
  .err { color: var(--danger-text) !important; font-size: 12px; margin: 6px 0 0; }
</style>
