<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Inside the builder's preview: one real product drawn with the unsaved design.
-->
<script lang="ts">
  import ProductPage from '../renderer/pdp/ProductPage.svelte';
  import PdpStoreHeader from '../renderer/pdp/PdpStoreHeader.svelte';
  import StoreFooter from '../renderer/StoreFooter.svelte';
  import { fetchProduct } from '../../lib/pdp/pdpRepository.js';
  import { send } from '../../lib/preview/previewProtocol.js';
  import { designFor } from '../../lib/pdp/pdpDesign.js';
  import { pageStyleTags } from '../../lib/styles/pageStyleTags.js';
  import { effectiveFeatures } from '../../lib/search/pageSource.js';
  import type { PageConfig } from '../../lib/types.js';
  import type { PdpProduct } from '../../lib/pdp/pdpTypes.js';

  export let config: PageConfig;
  export let indexId: string;
  export let docId: string;

  let data: PdpProduct | null = null;
  let error = '';
  let seq = 0;

  $: load(indexId, docId);
  $: design = designFor(config, indexId);
  $: styleTags = pageStyleTags(config, design.custom_css);
  // Same rule as the store: no button when the page's Add to cart feature is off.
  $: cart = effectiveFeatures(config).add_to_cart;

  async function load(idx: string, id: string): Promise<void> {
    const mine = ++seq;
    error = '';
    if (!idx || !id) { data = null; error = 'This index has no products to preview yet.'; return; }
    try {
      const res = await fetchProduct(idx, id);
      if (mine === seq) data = res;
    } catch {
      if (mine === seq) { data = null; error = 'This product can’t be shown. Check the product page API is on in ISP, and the product id.'; }
    }
  }
</script>

{@html styleTags}
<div class="product-preview isp-page">
  {#if error}
    <p class="msg">{error}</p>
  {:else if data}
    {#if design.header}<PdpStoreHeader {config} {cart} homeHref="#" inert />{/if}
    <ProductPage product={data.product} labels={data.labels} {design} {indexId} {cart} backHref="#" editable
                 crumbs={[{ label: config.page_title || 'Store', href: '#' }]}
                 on:edit={e => send(window.parent, { type: 'isp-preview:pdp-edit', indexId, edit: e.detail })} />
    {#if design.footer}<StoreFooter {config} />{/if}
  {:else}
    <p class="msg">Loading product…</p>
  {/if}
</div>

<style>
  .product-preview { min-height: 100vh; display: flex; flex-direction: column; background: var(--bg, #f7f7f9); }
  .product-preview > :global(.pdp) { flex: 1; width: 100%; box-sizing: border-box; }
  .msg { padding: 40px; color: #6b7280; font: 14px system-ui, sans-serif; }
</style>
