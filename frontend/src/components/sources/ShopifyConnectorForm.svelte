<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Shopify store connector form, shared by the create wizard, the Rebuild dialog
  and the connector tab. The parent owns the state; see
  ShopifyConnectorForm.helpers.ts for initShopifyForm / validateShopifyForm /
  buildShopifyConfig.

  Usage:
    let shopify = initShopifyForm(savedConnector);
    <ShopifyConnectorForm bind:state={shopify} />
-->
<script lang="ts">
  import { storeHost, usesAdminApi, type ShopifyFormState } from './ShopifyConnectorForm.helpers';
  import ShopifyTokenField from './ShopifyTokenField.svelte';

  export let state: ShopifyFormState;

  $: host = storeHost(state.storeUrl);
  $: usingAdmin = usesAdminApi(state);
</script>

<div class="shopify-form">
  <label class="field">Store URL
    <input bind:value={state.storeUrl} placeholder="mystore.myshopify.com or https://shop.example.com"
           autocomplete="off" spellcheck="false" />
  </label>
  <p class="help">
    {#if host}
      {usingAdmin
        ? `Reads products from ${host} with the Admin API.`
        : `Reads the public catalogue at https://${host}/products.json — no token needed for most stores.`}
    {:else}
      Your *.myshopify.com address or the storefront URL.
    {/if}
  </p>

  <ShopifyTokenField bind:state />
  {#if usingAdmin && !(state.tokenSaved && state.tokenAction === 'keep')}
    <p class="help">Create a custom app in Shopify admin (Settings → Apps → Develop apps) with the
      <code>read_products</code> scope, then paste its Admin API access token. It is stored encrypted and never shown again.</p>
  {/if}

  <div class="row">
    <label class="field">Max products <span class="hint">(0 = all)</span>
      <input type="number" bind:value={state.maxProducts} min="0" max="200000" />
    </label>
    {#if usingAdmin}
      <label class="field">API version <span class="hint">(YYYY-MM)</span>
        <input bind:value={state.apiVersion} placeholder="2026-10" />
      </label>
    {/if}
  </div>

  <label class="check"><input type="checkbox" bind:checked={state.includeUnavailable} /> Include sold-out products</label>
  {#if usingAdmin}
    <label class="check"><input type="checkbox" bind:checked={state.includeDrafts} /> Include draft and archived products</label>
  {/if}
  {#if host}
    <p class="help" data-testid="refresh-note">
      {usingAdmin
        ? 'Later imports and scheduled refreshes fetch only products changed since the last successful run.'
        : 'Later imports re-read the whole public catalogue (it can’t be filtered by date) but only re-index changed products.'}
      Products removed from the store are removed from the index after a full read.
    </p>
  {/if}
</div>

<style>
  .shopify-form { display: flex; flex-direction: column; gap: 11px; }
  .row   { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .field { display: flex; flex-direction: column; gap: 5px; font-size: 12px; color: var(--text-4); }
  .hint  { font-size: 10px; color: var(--text-5); font-weight: 400; }
  .help  { margin: -4px 0 0; font-size: 11px; color: var(--text-5); line-height: 1.45; }
  code   { font-size: 10.5px; background: var(--bg); padding: 1px 4px; border-radius: 4px; }
  input:not([type='checkbox']) {
    background: var(--bg-3); border: 1px solid var(--border); border-radius: 6px;
    padding: 7px 10px; color: var(--text-2); font-size: 12px; font-family: inherit; min-width: 0;
  }
  input:focus { outline: none; border-color: var(--accent); }
  .check { display: flex; align-items: center; gap: 7px; font-size: 12px; color: var(--text-3); cursor: pointer; }
</style>
