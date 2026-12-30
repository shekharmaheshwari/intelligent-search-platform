<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Switch the builder between designing the search page and the product page.
-->
<script lang="ts">
  import { pageKind } from '../../../lib/pdp/pdpStore.js';
  import { showPreview } from '../../../lib/stores/previewStore.js';

  export let canDesign = false;

  function pick(kind: 'search' | 'product') {
    pageKind.set(kind);
    if (kind === 'product') showPreview();      // the product page is designed on the live preview
  }
</script>

<div class="kind" role="group" aria-label="Page to design">
  <button class:on={$pageKind === 'search'} aria-pressed={$pageKind === 'search'} on:click={() => pick('search')}>Search page</button>
  <button class:on={$pageKind === 'product'} aria-pressed={$pageKind === 'product'} disabled={!canDesign}
          title={canDesign ? 'Design the page a product opens on' : 'Choose an index or pipeline first'}
          on:click={() => pick('product')}>Product page</button>
</div>

<style>
  .kind   { display: flex; border: 1px solid #d1d5db; border-radius: 6px; overflow: hidden; }
  button  { padding: 7px 12px; border: none; background: #fff; font-size: 12px; cursor: pointer; color: #374151; }
  button + button { border-left: 1px solid #e5e7eb; }
  .on     { background: #eef2ff; color: #4338ca; font-weight: 600; }
  button:disabled { opacity: .45; cursor: not-allowed; }
</style>
