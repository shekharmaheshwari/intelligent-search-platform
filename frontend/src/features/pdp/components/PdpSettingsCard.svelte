<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->

<script lang="ts">
  /** Master switch for the product page API, and the endpoint a storefront calls. */
  import { API_BASE } from '../../../lib/http';
  import { productPath } from '../pdp.helpers';

  export let enabled: boolean;
  export let indexId: string;
  export let sampleId = '';

  $: endpoint = `GET ${API_BASE}${productPath(indexId, sampleId)}`;
</script>

<div class="card">
  <div class="head">
    <div>
      <div class="title">Product details page API</div>
      <div class="desc">Choose which fields the public product API returns for one product. Fields that are off never leave the server, and embeddings never do.</div>
    </div>
    <label class="switch">
      <input type="checkbox" bind:checked={enabled} />
      <span>Enable product page API</span>
    </label>
  </div>
  <div class="endpoint" class:off={!enabled}>
    <span class="label">Endpoint (no login)</span>
    <code>{endpoint}</code>
  </div>
</div>

<style>
  .card {
    display: flex; flex-direction: column; gap: 12px;
    background: var(--bg-2); border: 1px solid var(--border); border-radius: 8px; padding: 16px;
  }
  .head { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; }
  .title { font-size: 15px; font-weight: 600; color: var(--text); margin-bottom: 4px; }
  .desc { font-size: 13px; color: var(--text-5); line-height: 1.5; max-width: 620px; }
  .switch { display: flex; align-items: center; gap: 8px; font-size: 13px; font-weight: 600; color: var(--text); cursor: pointer; }
  .switch input { width: 16px; height: 16px; accent-color: var(--accent); }
  .endpoint { display: flex; flex-direction: column; gap: 4px; }
  .endpoint.off { opacity: 0.55; }
  .label { font-size: 11px; text-transform: uppercase; letter-spacing: .04em; color: var(--text-5); }
  code {
    font-size: 12px; color: var(--text-3); background: var(--bg-3); border: 1px solid var(--border);
    border-radius: 6px; padding: 6px 8px; overflow-wrap: anywhere;
  }
</style>
