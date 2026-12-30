<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->

<script lang="ts">
  import { indexService } from '../../lib/services/indexes/IndexService';
  import S3ConnectorFields from './S3ConnectorFields.svelte';
  import { initS3FromConnector, validateS3, buildS3Config } from './S3ConnectorTab.helpers';

  export let indexId: string;
  export let connector: Record<string, unknown> = {};

  let state = initS3FromConnector(connector);

  let saving = false;
  let err    = '';
  let saved  = false;

  /** Persist the connector config. Does not start an ingest — use Rebuild for that. */
  async function save() {
    err = validateS3(state);
    if (err) return;
    saving = true; saved = false;
    try {
      await indexService.saveS3Connector(indexId, buildS3Config(state, false));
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
  <S3ConnectorFields bind:state showCredentials={false} />

  {#if err}<p class="err" role="alert">{err}</p>{/if}
  <div class="actions">
    <span class="save-hint">Saving does not re-read the bucket — run a rebuild to apply changes.</span>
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
  .actions { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding-top: 4px; }
  .save-hint { font-size: 11px; color: var(--text-5); }
  .btn-save {
    background: var(--accent); border: none; border-radius: 6px; flex-shrink: 0;
    color: #fff; font-size: 12px; font-weight: 600; padding: 6px 18px; cursor: pointer;
  }
  .btn-save:hover:not(:disabled) { background: var(--accent-hover); }
  .btn-save:disabled { opacity: 0.4; cursor: not-allowed; }
  .err { color: var(--danger-text) !important; font-size: 12px; margin: 6px 0 0; }
</style>
