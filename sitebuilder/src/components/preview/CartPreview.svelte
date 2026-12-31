<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Inside the builder's preview: the cart page drawn with the unsaved design
  and a sample cart, so it can be arranged before anything is bought.
-->
<script lang="ts">
  import CartPage from '../renderer/cart/CartPage.svelte';
  import PdpStoreHeader from '../renderer/pdp/PdpStoreHeader.svelte';
  import StoreFooter from '../renderer/StoreFooter.svelte';
  import { cartDesignOf } from '../../lib/cartpage/cartDesign.js';
  import { sampleCart } from '../../lib/cartpage/sampleCart.js';
  import { previewCheckout } from '../../lib/cartpage/checkoutView.js';
  import { send } from '../../lib/preview/previewProtocol.js';
  import { pageStyleTags } from '../../lib/styles/pageStyleTags.js';
  import type { PageConfig } from '../../lib/types.js';

  export let config: PageConfig;

  $: design = cartDesignOf(config);
  $: styleTags = pageStyleTags(config, design.custom_css);
  $: store = config.page_title || 'Store';
  const cart = sampleCart();
</script>

{@html styleTags}
<div class="cart-preview isp-page">
  {#if design.header}<PdpStoreHeader {config} cart homeHref="#" inert />{/if}
  <CartPage {design} {cart} backHref="#" crumbs={[{ label: store, href: '#' }, { label: 'Cart', href: '#' }]}
            checkout={previewCheckout} editable on:edit={e => send(window.parent, { type: 'isp-preview:cart-edit', edit: e.detail })} />
  {#if design.footer}<StoreFooter {config} />{/if}
</div>

<style>
  .cart-preview { min-height: 100vh; display: flex; flex-direction: column; background: var(--bg, #f7f7f9); }
  .cart-preview > :global(.layout) { flex: 1; }
</style>
