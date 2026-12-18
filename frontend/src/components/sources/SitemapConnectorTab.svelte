<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->

<script lang="ts">
  import { indexService } from '../../lib/services/indexes/IndexService';
  import WebsiteConnectorForm from './WebsiteConnectorForm.svelte';
  import { initWebsiteForm, validateWebsiteForm, buildWebsiteConfig } from './WebsiteConnectorForm.helpers';

  export let indexId: string;
  export let connector: Record<string, unknown> = {};

  let website = initWebsiteForm(connector);
  let saving = false;
  let err    = '';
  let saved  = false;

  async function save() {
    err = validateWebsiteForm(website);
    if (err) return;
    saving = true; saved = false;
    try {
      await indexService.saveSitemapConnector(indexId, buildWebsiteConfig(website));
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
  <WebsiteConnectorForm bind:state={website} showWorkers />

  {#if err}<p class="err">{err}</p>{/if}
  <div class="actions">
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
  .actions { display: flex; justify-content: flex-end; padding-top: 4px; }
  .btn-save {
    background: var(--accent); border: none; border-radius: 6px;
    color: #fff; font-size: 12px; font-weight: 600; padding: 6px 18px; cursor: pointer;
  }
  .btn-save:hover:not(:disabled) { background: var(--accent-hover); }
  .btn-save:disabled { opacity: 0.4; cursor: not-allowed; }
  .err { color: var(--danger-text) !important; font-size: 12px; margin: 6px 0 0; }
</style>
