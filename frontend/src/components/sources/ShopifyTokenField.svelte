<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Admin API token input for ShopifyConnectorForm. A saved token is never sent
  back by the API, so it shows as "••• saved" with Replace / Remove; see
  tokenToSend() in ShopifyConnectorForm.helpers.ts for what gets sent.
-->
<script lang="ts">
  import type { ShopifyFormState } from './ShopifyConnectorForm.helpers';

  export let state: ShopifyFormState;

  let showToken = false;

  $: editing = !state.tokenSaved || state.tokenAction === 'replace';

  function setAction(action: ShopifyFormState['tokenAction']) {
    state = { ...state, tokenAction: action, accessToken: '' };
  }
</script>

<div class="field">
  <span>Admin API access token <span class="hint">(optional — for stores that hide /products.json)</span></span>
  {#if editing}
    <div class="secret">
      {#if showToken}
        <input bind:value={state.accessToken} placeholder="shpat_…" autocomplete="off" spellcheck="false"
               aria-label="Admin API access token" />
      {:else}
        <input type="password" bind:value={state.accessToken} placeholder="shpat_…" autocomplete="new-password"
               aria-label="Admin API access token" />
      {/if}
      <button type="button" class="btn" on:click={() => (showToken = !showToken)}
              aria-label={showToken ? 'Hide token' : 'Show token'}>{showToken ? 'Hide' : 'Show'}</button>
      {#if state.tokenSaved}
        <button type="button" class="btn" on:click={() => setAction('keep')}>Cancel</button>
      {/if}
    </div>
  {:else if state.tokenAction === 'remove'}
    <div class="secret">
      <span class="saved removed">Token will be removed on save — the public catalogue will be read.</span>
      <button type="button" class="btn" on:click={() => setAction('keep')}>Undo</button>
    </div>
  {:else}
    <div class="secret">
      <span class="saved" data-testid="token-saved">••••••••  saved</span>
      <button type="button" class="btn" on:click={() => setAction('replace')}>Replace</button>
      <button type="button" class="btn danger" on:click={() => setAction('remove')}>Remove</button>
    </div>
  {/if}
</div>

<style>
  .field  { display: flex; flex-direction: column; gap: 5px; font-size: 12px; color: var(--text-4); }
  .hint   { font-size: 10px; color: var(--text-5); font-weight: 400; }
  .secret { display: flex; gap: 6px; align-items: stretch; }
  input {
    flex: 1; background: var(--bg-3); border: 1px solid var(--border); border-radius: 6px;
    padding: 7px 10px; color: var(--text-2); font-size: 12px; font-family: inherit; min-width: 0;
  }
  input:focus { outline: none; border-color: var(--accent); }
  .saved  { flex: 1; background: var(--bg-3); border: 1px dashed var(--border-3); border-radius: 6px;
            padding: 7px 10px; color: var(--text-3); font-size: 12px; }
  .saved.removed { color: var(--text-5); font-style: italic; }
  .btn    { background: none; border: 1px solid var(--border-3); border-radius: 6px; color: var(--text-4);
            font-size: 11px; padding: 0 10px; cursor: pointer; }
  .btn:hover { border-color: var(--accent); color: var(--accent); }
  .btn.danger:hover { border-color: var(--danger, #e5484d); color: var(--danger, #e5484d); }
</style>
