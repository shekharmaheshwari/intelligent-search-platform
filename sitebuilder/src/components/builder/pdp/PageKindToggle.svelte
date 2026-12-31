<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Switch the builder between designing the search page, the product page and the cart page.
-->
<script lang="ts">
  import { pageKind, type PageKind } from '../../../lib/pdp/pdpStore.js';
  import { showPreview } from '../../../lib/stores/previewStore.js';
  import { features, loadFeatures } from '../../../lib/features/featureStore.js';
  import { onMount } from 'svelte';

  export let canDesign = false;

  onMount(() => { loadFeatures(); });
  // The cart page is designed only when ISP sells (commerce on); off while loading.
  $: if (!$features.commerce && $pageKind === 'cart') pageKind.set('search');

  function pick(kind: PageKind) {
    pageKind.set(kind);
    if (kind !== 'search') showPreview();       // product and cart pages are designed on the live preview
  }
</script>

<div class="kind" role="group" aria-label="Page to design">
  <button class:on={$pageKind === 'search'} aria-pressed={$pageKind === 'search'} on:click={() => pick('search')}>Search page</button>
  <button class:on={$pageKind === 'product'} aria-pressed={$pageKind === 'product'} disabled={!canDesign}
          title={canDesign ? 'Design the page a product opens on' : 'Choose an index or pipeline first'}
          on:click={() => pick('product')}>Product page</button>
  {#if $features.commerce}
    <button class:on={$pageKind === 'cart'} aria-pressed={$pageKind === 'cart'} disabled={!canDesign}
            title={canDesign ? 'Design the cart page' : 'Choose an index or pipeline first'}
            on:click={() => pick('cart')}>Cart page</button>
  {/if}
</div>

<style>
  .kind   { display: flex; border: 1px solid #d1d5db; border-radius: 6px; overflow: hidden; }
  button  { padding: 7px 12px; border: none; background: #fff; font-size: 12px; cursor: pointer; color: #374151; }
  button + button { border-left: 1px solid #e5e7eb; }
  .on     { background: #eef2ff; color: #4338ca; font-weight: 600; }
  button:disabled { opacity: .45; cursor: not-allowed; }
</style>
