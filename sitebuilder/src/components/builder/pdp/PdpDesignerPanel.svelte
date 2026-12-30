<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Right-hand panel while designing the product page: the grid, and the
  components that go in it. Components are dragged into the preview's cells and
  back out again; the preview shows a real product.
-->
<script lang="ts">
  import PdpLayoutSettings from './PdpLayoutSettings.svelte';
  import PdpGridSettings from './PdpGridSettings.svelte';
  import PdpComponentPalette from './PdpComponentPalette.svelte';
  import PdpLookModal from './PdpLookModal.svelte';
  import CustomCssPanel from '../CustomCssPanel.svelte';
  import { config, pipelineTabs } from '../../../lib/stores/builderStore.js';
  import { pdpDesign, pdpIndexId, pdpSource, pdpTab, previewDocId } from '../../../lib/pdp/pdpStore.js';
  import { loadPdpSource, patchDesign } from '../../../lib/pdp/pdpController.js';
  import { ISP_UI_URL } from '../../../lib/auth.js';

  // Fields come from ISP; reload when the designed index (or pipeline tab) changes.
  $: void loadPdpSource($pdpIndexId);

  $: design = $pdpDesign;
  $: ispLabels = Object.fromEntries($pdpSource.fields.map(f => [f.name, f.label]));
  $: sourceTabs = $pipelineTabs.filter(t => t.key !== 'all');
  $: ispTabUrl = `${ISP_UI_URL}/?index=${encodeURIComponent($pdpIndexId)}&view=configure&tab=pdp`;

  let docDraft = '';
  $: docDraft = $previewDocId;

</script>

<aside class="panel" aria-label="Product page design">
  <div class="header">Product page</div>
  <div class="body">
    {#if $config.pipeline_id}
      <div class="group">
        <label for="pdp-tab">Products from</label>
        <select id="pdp-tab" value={$pdpIndexId} on:change={e => pdpTab.set(e.currentTarget.value)}>
          {#each sourceTabs as t}<option value={t.key}>{t.label}</option>{/each}
        </select>
        <span class="hint">Each tab has its own product page. Products opened from All use their own tab's.</span>
      </div>
    {/if}

    {#if $pdpSource.loading}
      <p class="note">Loading product fields…</p>
    {:else if $pdpSource.error}
      <p class="note error" role="alert">{$pdpSource.error}</p>
    {:else if !$pdpSource.enabled}
      <div class="note">
        <p>The product page API is off for this index.</p>
        <p>Turn it on and choose its fields in ISP, then come back.</p>
        <a href={ispTabUrl} target="_blank" rel="noopener">Open the PDP tab in ISP ↗</a>
      </div>
    {:else}
      <label class="switch">
        <input type="checkbox" checked={design.enabled} on:change={e => patchDesign({ enabled: e.currentTarget.checked })} />
        <span>
          <b>Open products on this page</b>
          <span class="hint">Off: product cards keep the quick view or store link.</span>
        </span>
      </label>

      <form class="group" on:submit|preventDefault={() => previewDocId.set(docDraft.trim())}>
        <label for="pdp-doc">Preview product id</label>
        <div class="inline">
          <input id="pdp-doc" type="text" placeholder={$pdpSource.sampleId || 'Product id'} bind:value={docDraft} />
          <button type="submit">Show</button>
        </div>
      </form>

      <PdpGridSettings {design} />
      <PdpComponentPalette {design} labels={ispLabels}>
        <span class="hint">Only fields ISP's PDP tab returns are listed. <a href={ispTabUrl} target="_blank" rel="noopener">Change them ↗</a></span>
      </PdpComponentPalette>
      <PdpLayoutSettings {design} />
      <CustomCssPanel target="pdp" />

    {/if}
  </div>
</aside>

<PdpLookModal />

<style>
  .panel   { width: 300px; flex-shrink: 0; border-left: 1px solid #e5e7eb; display: flex; flex-direction: column; background: #fafafa; }
  .header  { padding: 14px 16px; font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .06em;
             color: #6b7280; border-bottom: 1px solid #e5e7eb; }
  .body    { flex: 1; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 16px; }
  .group   { display: flex; flex-direction: column; gap: 6px; }
  label { font-size: 12px; font-weight: 600; color: #374151; }
  .hint    { font-weight: 400; font-size: 11px; color: #6b7280; line-height: 1.4; }
  .hint a, .note a { color: #4338ca; }
  select, input[type="text"] { padding: 7px 10px; border: 1px solid #d1d5db; border-radius: 6px; font-size: 12px;
                               font-family: inherit; background: #fff; color: #111; min-width: 0; }
  .inline  { display: flex; gap: 6px; }
  .inline input { flex: 1; }
  .inline button { padding: 6px 10px; border: 1px solid #d1d5db; border-radius: 6px; background: #fff; font-size: 12px; cursor: pointer; }
  .switch  { display: flex; gap: 10px; align-items: flex-start; padding: 10px; border: 1px solid #c7d2fe; border-radius: 8px;
             background: #eef2ff; cursor: pointer; }
  .switch input { width: 16px; height: 16px; margin-top: 1px; accent-color: #6366f1; flex: none; }
  .switch span { display: flex; flex-direction: column; gap: 2px; font-size: 12px; color: #1f2937; }
  .note    { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: #374151; line-height: 1.45;
             padding: 12px; border: 1px solid #fde68a; background: #fffbeb; border-radius: 8px; margin: 0; }
  .note p  { margin: 0; }
  .note.error { border-color: #fecaca; background: #fef2f2; color: #b91c1c; }
</style>
