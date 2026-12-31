<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The cart page: the design's grid with the cart page's components in it.
  In the builder preview (editable) it shows a sample cart and can be arranged.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import LayoutGrid from '../layout/LayoutGrid.svelte';
  import CartComponent from './CartComponent.svelte';
  import { cartComponentLabel, CART_SUMMARY, type CartPageDesign } from '../../../lib/cartpage/cartTypes.js';
  import { cellOf } from '../../../lib/layout/layoutGrid.js';
  import type { Cart, CartLine } from '../../../lib/cart/cartRepository.js';
  import type { Crumb } from '../../../lib/pdp/pdpLinks.js';
  import type { CheckoutView } from '../../../lib/cartpage/checkoutView.js';
  import type { LayoutEdit } from '../../../lib/layout/layoutTypes.js';

  export let design: CartPageDesign;
  export let cart: Cart | null;
  export let backHref = '';
  export let crumbs: Crumb[] = [];
  export let busy = false;
  export let checkout: CheckoutView;
  export let editable = false;
  export let onQuantity: (line: CartLine, quantity: number) => void = () => {};
  export let onRemove: (line: CartLine) => void = () => {};
  export let onCheckout: () => void = () => {};

  const dispatch = createEventDispatcher<{ edit: LayoutEdit }>();
  // The summary's cell stays on screen on desktop while the shopper scrolls the items.
  $: sticky = design.options.sticky_summary ? cellOf(design.rows, CART_SUMMARY) : null;
  $: stickyCss = sticky
    ? `<style>@media (min-width:721px){.cart-page [data-cell="${sticky.row}-${sticky.cell}"]{position:sticky;top:16px}}</style>` : '';
</script>

{@html stickyCss}
<LayoutGrid kind="cart-page" rows={design.rows} looks={design.looks ?? {}} {editable} nameOf={cartComponentLabel}
            on:edit={e => dispatch('edit', e.detail)}>
  <svelte:fragment slot="item" let:id>
    <CartComponent {id} {cart} options={design.options} {backHref} {crumbs} {busy} {checkout} {onQuantity} {onRemove} {onCheckout} />
  </svelte:fragment>
</LayoutGrid>
