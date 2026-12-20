<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Connector tab for a Shopify index: edit and save the store settings.
-->
<script lang="ts">
  import { indexService } from '../../lib/services/indexes/IndexService';
  import ShopifyConnectorForm from './ShopifyConnectorForm.svelte';
  import { initShopifyForm, validateShopifyForm, buildShopifyConfig } from './ShopifyConnectorForm.helpers';

  export let indexId: string;
  export let connector: Record<string, unknown> = {};

  let shopify = initShopifyForm(connector);
  let saving = false;
  let err    = '';
  let saved  = false;

  async function save() {
    err = validateShopifyForm(shopify);
    if (err) return;
    saving = true; saved = false;
    try {
      const meta = await indexService.saveShopifyConnector(indexId, buildShopifyConfig(shopify));
      // The response has the token redacted: the form switches to "saved" (or empty after Remove).
      const stored = meta.connectors.find((c) => c.type === 'shopify');
      if (stored) shopify = initShopifyForm(stored as unknown as Record<string, unknown>);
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
  <ShopifyConnectorForm bind:state={shopify} />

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
