<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Live stock & price card on the Connector tab: where the cart reads an item's
  real stock and price on every add and quantity change. Reuses the REST
  connector's request, curl paste and authentication fields.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { liveStockApi, type LiveStockResult } from '../../lib/liveStockApi';
  import CurlPasteField from './CurlPasteField.svelte';
  import RestRequestFields from './RestRequestFields.svelte';
  import RestAuthFields from './RestAuthFields.svelte';
  import {
    initLiveStockForm, validateLiveStockForm, buildLiveStockBody, formatCents, SECRET_FIELDS, type LiveStockForm,
  } from './LiveStockCard.helpers';

  export let indexId: string;
  /** The index's connector type: Shopify is offered only for Shopify indexes. */
  export let connectorType = '';

  let form: LiveStockForm = initLiveStockForm();
  let loading = true;
  let saving = false;
  let saved = false;
  let error = '';
  let authError = '';

  let testId = '';
  let testing = false;
  let testResult: LiveStockResult | null = null;
  let testError = '';

  $: savedSecrets = SECRET_FIELDS.filter(f => form.saved[f]);

  onMount(async () => {
    try { form = initLiveStockForm(await liveStockApi.get(indexId)); }
    catch (e) { error = String(e); }
    finally { loading = false; }
  });

  async function save() {
    error = authError || validateLiveStockForm(form);
    if (error) return;
    saving = true; saved = false;
    try {
      form = initLiveStockForm(await liveStockApi.save(indexId, buildLiveStockBody(form)));
      saved = true;
      setTimeout(() => { saved = false; }, 2000);
    } catch (e) {
      error = String(e);
    } finally {
      saving = false;
    }
  }

  async function runTest() {
    if (!testId.trim()) return;
    testing = true; testResult = null; testError = '';
    try {
      const r = await liveStockApi.test(indexId, testId.trim());
      if (r.ok) testResult = r.result; else testError = r.error;
    } catch (e) {
      testError = String(e);
    } finally {
      testing = false;
    }
  }
</script>

<section class="card" aria-label="Live stock and price">
  <div class="head">
    <span class="title">Live stock &amp; price</span>
    <span class="sub">The cart checks this on every add and quantity change, instead of trusting the indexed copy.</span>
  </div>

  {#if loading}
    <p class="muted">Loading…</p>
  {:else}
    <div class="sources" role="radiogroup" aria-label="Source">
      <label class="src"><input type="radio" bind:group={form.source} value="none" />
        <span><strong>Index fields</strong> — use the indexed price and stock (no live check)</span></label>
      {#if connectorType === 'shopify'}
        <label class="src"><input type="radio" bind:group={form.source} value="shopify" />
          <span><strong>Shopify</strong> — the store's product page data (in stock and price; no quantities)</span></label>
      {/if}
      <label class="src"><input type="radio" bind:group={form.source} value="rest" />
        <span><strong>REST API</strong> — your inventory API; <code>{'{id}'}</code> in the URL or body is the item id</span></label>
    </div>

    {#if form.source === 'rest'}
      <CurlPasteField bind:url={form.url} bind:method={form.method} bind:headersRaw={form.headersRaw} bind:body={form.body} />
      <RestRequestFields bind:url={form.url} bind:method={form.method} bind:headersRaw={form.headersRaw} bind:body={form.body} />
      <RestAuthFields bind:auth={form.auth} bind:error={authError} />
      {#if savedSecrets.length && form.auth.type !== 'none'}
        <p class="hint">A saved {savedSecrets.join(', ').replace(/_/g, ' ')} is kept when its box is left blank.</p>
      {/if}

      <fieldset class="paths">
        <legend>Where the answer keeps each value <span class="muted">(dot paths, e.g. <code>data.qty</code>)</span></legend>
        <label>In stock <input bind:value={form.available_path} placeholder="data.in_stock" /></label>
        <label>Quantity <input bind:value={form.quantity_path} placeholder="data.quantity" /></label>
        <label>Price <input bind:value={form.price_path} placeholder="data.price" /></label>
        <label>Currency <input bind:value={form.currency_path} placeholder="data.currency" /></label>
      </fieldset>
    {/if}

    {#if form.source !== 'none'}
      <div class="behaviour">
        <label>Timeout (s) <input type="number" min="0.2" max="10" step="0.1" bind:value={form.timeout_s} /></label>
        <label>Cache (s) <input type="number" min="0" max="300" step="1" bind:value={form.cache_s} /></label>
        <label>If the API can't be reached
          <select bind:value={form.on_error}>
            <option value="allow">Use the indexed values</option>
            <option value="refuse">Refuse the cart change</option>
          </select>
        </label>
      </div>
    {/if}

    {#if error}<p class="err" role="alert">{error}</p>{/if}
    <div class="actions">
      <button class="btn-save" on:click={save} disabled={saving}>
        {saving ? 'Saving…' : saved ? '✓ Saved' : 'Save live stock'}
      </button>
    </div>

    {#if form.source !== 'none'}
      <div class="test">
        <span class="test-label">Check an item (uses the saved settings)</span>
        <div class="test-row">
          <input bind:value={testId} placeholder="Item id from this index" aria-label="Item id to test"
                 on:keydown={e => { if (e.key === 'Enter') runTest(); }} />
          <button class="btn-test" on:click={runTest} disabled={testing || !testId.trim()}>{testing ? 'Checking…' : 'Check now'}</button>
        </div>
        {#if testResult}
          <dl class="result">
            <dt>In stock</dt><dd>{testResult.available === null ? '—' : testResult.available ? 'Yes' : 'No'}</dd>
            <dt>Quantity</dt><dd>{testResult.quantity ?? '—'}</dd>
            <dt>Price</dt><dd>{formatCents(testResult.price_cents, testResult.currency)}</dd>
            <dt>Took</dt><dd>{testResult.elapsed_ms} ms</dd>
          </dl>
        {/if}
        {#if testError}<p class="err" role="alert">{testError}</p>{/if}
      </div>
    {/if}
  {/if}
</section>

<style>
  .card { display: flex; flex-direction: column; gap: 12px; padding: 16px 18px;
          background: var(--bg-2); border: 1px solid var(--border); border-radius: 8px; }
  .head { display: flex; flex-direction: column; gap: 2px; }
  .title { font-size: 14px; font-weight: 600; color: var(--text-2); }
  .sub, .muted, .hint { font-size: 12px; color: var(--text-5); line-height: 1.4; margin: 0; }
  .sources { display: flex; flex-direction: column; gap: 6px; }
  .src { display: flex; gap: 8px; align-items: baseline; font-size: 13px; color: var(--text-3); cursor: pointer; }
  .src strong { color: var(--text-2); }
  code { font-size: 11px; }
  .paths { border: 1px solid var(--border); border-radius: 6px; padding: 10px 12px 12px; margin: 0;
           display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  .paths legend { font-size: 12px; font-weight: 600; color: var(--text-3); padding: 0 4px; }
  .paths label, .behaviour label { display: flex; flex-direction: column; gap: 5px; font-size: 12px; color: var(--text-4); }
  .behaviour { display: flex; gap: 16px; flex-wrap: wrap; }
  input:not([type='radio']), select {
    background: var(--bg); border: 1px solid var(--border-2); border-radius: 5px;
    padding: 6px 8px; font-size: 13px; color: var(--text); font-family: inherit;
  }
  .behaviour input { width: 90px; }
  input:focus, select:focus { outline: none; border-color: var(--accent); }
  .err { margin: 0; font-size: 12px; color: var(--danger-text, #dc2626); }
  .actions { display: flex; justify-content: flex-end; }
  .btn-save, .btn-test { background: var(--accent); color: #fff; border: none; border-radius: 6px;
                         padding: 8px 18px; font-size: 13px; font-weight: 600; cursor: pointer; }
  .btn-test { padding: 6px 14px; }
  .btn-save:disabled, .btn-test:disabled { opacity: 0.5; cursor: default; }
  .test { display: flex; flex-direction: column; gap: 8px; border-top: 1px solid var(--border); padding-top: 12px; }
  .test-label { font-size: 11px; font-weight: 600; color: var(--text-4); text-transform: uppercase; letter-spacing: 0.04em; }
  .test-row { display: flex; gap: 8px; }
  .test-row input { flex: 1; }
  .result { display: grid; grid-template-columns: max-content 1fr; gap: 4px 14px; margin: 0; font-size: 13px; }
  .result dt { color: var(--text-4); }
  .result dd { margin: 0; color: var(--text-2); }
</style>
