<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  One cart page component, by its id (lib/cartpage/cartTypes.ts). Adding a
  component means a new id there and a branch here; the grid doesn't change.
-->
<script lang="ts">
  import CartLines from './CartLines.svelte';
  import CartSummary from './CartSummary.svelte';
  import CheckoutButton from './CheckoutButton.svelte';
  import PdpTrail from '../pdp/PdpTrail.svelte';
  import {
    CART_BACK, CART_CRUMBS, CART_LINES, CART_NOTE, CART_SUMMARY, CART_TITLE, CHECKOUT, CONTINUE,
    type CartPageOptions,
  } from '../../../lib/cartpage/cartTypes.js';
  import type { Cart, CartLine } from '../../../lib/cart/cartRepository.js';
  import type { Crumb } from '../../../lib/pdp/pdpLinks.js';
  import type { CheckoutView } from '../../../lib/cartpage/checkoutView.js';

  export let id: string;
  export let cart: Cart | null;
  export let options: CartPageOptions;
  export let backHref = '';
  export let crumbs: Crumb[] = [];
  export let busy = false;
  export let checkout: CheckoutView;
  export let onQuantity: (line: CartLine, quantity: number) => void = () => {};
  export let onRemove: (line: CartLine) => void = () => {};
  export let onCheckout: () => void = () => {};

  $: empty = !cart || cart.items.length === 0;
</script>

{#if id === CART_TITLE}
  {#if options.title}<h1 class="cart-title">{options.title}</h1>{/if}
{:else if id === CART_LINES}
  <CartLines {cart} emptyText={options.empty_text} showImages={options.show_images} compact={options.compact} {busy} {onQuantity} {onRemove} />
{:else if id === CART_SUMMARY}
  <CartSummary {cart} />
{:else if id === CHECKOUT && checkout.available === false}
  <p class="checkout-unavailable" role="status">{checkout.reason}</p>
{:else if id === CHECKOUT}
  <CheckoutButton label={options.checkout_label} disabled={empty || !checkout.ready} reason={empty ? '' : checkout.reason}
                  busy={checkout.busy} error={checkout.error} on:checkout={onCheckout} />
{:else if id === CONTINUE}
  {#if backHref}<a class="cart-continue" href={backHref}>{options.continue_label}</a>{/if}
{:else if id === CART_NOTE}
  {#if options.note}<p class="cart-note">{options.note}</p>{/if}
{:else if id === CART_BACK || id === CART_CRUMBS}
  <PdpTrail kind={id === CART_BACK ? 'back' : 'crumbs'} {backHref} {crumbs} />
{/if}

<style>
  .checkout-unavailable { color: var(--text-muted, #4b5563); font-size: 14px; }
  .cart-title { margin: 0; font-size: var(--pdp-font-size, 28px); color: var(--pdp-color, inherit); }
  .cart-continue { display: block; text-align: center; color: var(--pdp-color, var(--accent, #6366f1)); font-size: var(--pdp-font-size, 14px); text-decoration: none; }
  .cart-continue:hover { text-decoration: underline; }
  .cart-note { margin: 0; white-space: pre-line; font-size: var(--pdp-font-size, 13px); color: var(--pdp-color, var(--text-muted, #6b7280)); }
</style>
