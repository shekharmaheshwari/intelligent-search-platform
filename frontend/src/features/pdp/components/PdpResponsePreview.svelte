<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->

<script lang="ts">
  /** The saved public response for one document, exactly as a storefront gets it. */
  import { pdpRepository } from '../PdpRepository';

  export let indexId: string;
  export let docId: string;
  export let enabled: boolean;
  /** Bump after a save to fetch again. */
  export let version = 0;

  let json = '';
  let message = '';
  let loading = false;
  /** The document shown; follows ``docId`` until someone picks another. */
  let editId = docId;
  /** What's typed in the id box. */
  let draftId = docId;
  /** Bumped by every load; a response for an older load is dropped. */
  let generation = 0;

  $: editId = draftId = docId;
  $: load(indexId, editId, enabled, version);

  async function load(idx: string, id: string, on: boolean, _v: number): Promise<void> {
    const mine = ++generation;
    json = '';
    message = '';
    loading = false;
    if (!on) { message = 'Turn on the product page API and save to see the response.'; return; }
    if (!id) { message = 'This index has no documents yet.'; return; }
    loading = true;
    let text = '';
    let failed = false;
    try {
      text = JSON.stringify(await pdpRepository.getProduct(idx, id), null, 2);
    } catch {
      failed = true;
    }
    if (mine !== generation) return;          // a newer selection or save took over
    json = text;
    message = failed ? 'No product with that id, or the settings aren’t saved yet.' : '';
    loading = false;
  }
</script>

<div class="preview">
  <div class="head">
    <span class="title">Response preview</span>
    <form class="pick" on:submit|preventDefault={() => (editId = draftId.trim())}>
      <label for="pdp-preview-id">Document id</label>
      <input id="pdp-preview-id" type="text" bind:value={draftId} />
      <button type="submit">Show</button>
    </form>
  </div>
  <p class="hint">Shows the saved settings. Save to update it.</p>
  {#if loading}
    <p class="msg">Loading…</p>
  {:else if message}
    <p class="msg">{message}</p>
  {:else}
    <pre>{json}</pre>
  {/if}
</div>

<style>
  .preview {
    display: flex; flex-direction: column; gap: 8px;
    background: #0f1720; color: #d7e1ea; border-radius: 8px; padding: 14px; min-width: 0;
  }
  .head { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }
  .title { font-size: 13px; font-weight: 600; color: #fff; }
  .pick { display: flex; align-items: center; gap: 6px; font-size: 12px; color: #9fb0c0; }
  .pick input {
    width: 130px; background: #1b2631; border: 1px solid #2c3a48; border-radius: 6px;
    color: #e6edf3; padding: 4px 8px; font-size: 12px; font-family: inherit;
  }
  .pick button {
    background: #1b2631; border: 1px solid #2c3a48; border-radius: 6px; color: #e6edf3;
    padding: 4px 10px; font-size: 12px; cursor: pointer;
  }
  .hint { font-size: 11px; color: #9fb0c0; margin: 0; }
  .msg { font-size: 13px; color: #9fb0c0; margin: 0; }
  pre {
    margin: 0; font-size: 12px; line-height: 1.55; white-space: pre-wrap; overflow-wrap: anywhere;
    font-family: ui-monospace, Menlo, monospace; max-height: 520px; overflow: auto;
  }
</style>
