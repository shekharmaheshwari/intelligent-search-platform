<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  A product page on the live storefront: the page's theme, the search page's
  header and footer (each can be turned off), and the product drawn with its
  index's design.
-->
<script lang="ts">
  import ProductPage from './ProductPage.svelte';
  import PdpStoreHeader from './PdpStoreHeader.svelte';
  import StoreFooter from '../StoreFooter.svelte';
  import { designFor } from '../../../lib/pdp/pdpDesign.js';
  import { backTrail } from '../../../lib/pdp/pdpLinks.js';
  import { effectiveFeatures } from '../../../lib/search/pageSource.js';
  import { pageStyleTags } from '../../../lib/styles/pageStyleTags.js';
  import type { PageConfig } from '../../../lib/types.js';

  export let config: PageConfig;
  export let pageId: string;
  export let indexId: string;
  export let product: Record<string, unknown>;
  export let labels: Record<string, string> = {};

  $: store = config.page_title || 'Store';
  $: trailOpts = { pipeline: !!config.pipeline_id, indexId };
  // The server can't see where the shopper came from; the browser fills that in when it starts.
  $: trail = backTrail(pageId, store, trailOpts);

  $: cart = effectiveFeatures(config).add_to_cart;
  $: design = designFor(config, indexId);
  $: styleTags = pageStyleTags(config, design.custom_css);
</script>

{@html styleTags}
<div class="pdp-store isp-page">
  {#if design.header}<PdpStoreHeader {config} {cart} homeHref={trail.crumbs[0]?.href ?? trail.back} />{/if}
  <main class="pdp-main">
    <ProductPage {product} {labels} {design} {indexId} {cart} pageId={cart ? pageId : ''} backHref={trail.back} crumbs={trail.crumbs} />
  </main>
  {#if design.footer}<StoreFooter {config} />{/if}
</div>

<style>
  .pdp-store { min-height: 100vh; display: flex; flex-direction: column; background: var(--bg, #f7f7f9);
               color: var(--text, #111827); font-family: var(--font, system-ui, sans-serif); }
  .pdp-main { flex: 1; }
</style>
