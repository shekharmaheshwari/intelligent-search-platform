<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The cart page on the live storefront: the page's theme, the search page's
  header and footer (each can be turned off) and the shopper's own cart.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import CartPage from './CartPage.svelte';
  import PdpStoreHeader from '../pdp/PdpStoreHeader.svelte';
  import StoreFooter from '../StoreFooter.svelte';
  import { cart, loadCart, removeFromCart, setQuantity } from '../../../lib/cart/cartStore.js';
  import { cartDesignOf } from '../../../lib/cartpage/cartDesign.js';
  import { cartTrail } from '../../../lib/cartpage/cartLinks.js';
  import { checkoutFor, type CheckoutView } from '../../../lib/cartpage/checkoutView.js';
  import { startCheckout } from '../../../lib/checkout/checkoutController.js';
  import { pageStyleTags } from '../../../lib/styles/pageStyleTags.js';
  import type { CartLine } from '../../../lib/cart/cartRepository.js';
  import type { PageConfig } from '../../../lib/types.js';

  export let config: PageConfig;
  export let pageId: string;
  /** Whether a payment connection is set up for this store (from ISP). */
  export let checkoutReady = false;
  /** From the server: false when ISP has commerce off (saved Checkout buttons are hidden). */
  export let commerce = false;

  let busy = false;
  let error = '';
  let checkout: CheckoutView = checkoutFor(commerce, checkoutReady);

  $: design = cartDesignOf(config);
  $: styleTags = pageStyleTags(config, design.custom_css);
  $: trail = cartTrail(pageId, config.page_title || 'Store');

  onMount(() => { trail = cartTrail(pageId, config.page_title || 'Store'); loadCart(); });

  async function run(fn: () => Promise<void>) {
    busy = true; error = '';
    try { await fn(); } catch (e) { error = e instanceof Error ? e.message : 'Could not update the cart'; }
    finally { busy = false; }
  }
  const onQuantity = (l: CartLine, q: number) => run(() => (q < 1 ? removeFromCart(l.index_id, l.doc_id) : setQuantity(l.index_id, l.doc_id, q)));
  const onRemove = (l: CartLine) => run(() => removeFromCart(l.index_id, l.doc_id));

  async function onCheckout() {
    if (!$cart) return;
    checkout = { ...checkout, busy: true, error: '' };
    const result = await startCheckout($cart.id, pageId);
    if (result.kind === 'redirect') { window.location.assign(result.url); return; }
    checkout = { ...checkout, busy: false, error: result.kind === 'error' ? result.message : '' };
  }
</script>

{@html styleTags}
<div class="cart-store isp-page">
  {#if design.header}<PdpStoreHeader {config} cart homeHref={trail.crumbs[0]?.href ?? trail.back} />{/if}
  <main class="cart-main">
    {#if error}<p class="cart-err" role="alert">{error}</p>{/if}
    <CartPage {design} cart={$cart} backHref={trail.back} crumbs={trail.crumbs} {busy} {checkout} {onQuantity} {onRemove} {onCheckout} />
  </main>
  {#if design.footer}<StoreFooter {config} />{/if}
</div>

<style>
  .cart-store { min-height: 100vh; display: flex; flex-direction: column; background: var(--bg, #f7f7f9);
                color: var(--text, #111827); font-family: var(--font, system-ui, sans-serif); }
  .cart-main { flex: 1; }
  .cart-err { max-width: var(--content-max, 1160px); margin: 16px auto 0; padding: 0 var(--side-pad, 24px); color: #dc2626; font-size: 14px; }
</style>
