<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The cart's products, or the empty-cart message when there are none.
-->
<script lang="ts">
  import CartLineRow from './CartLineRow.svelte';
  import type { Cart, CartLine } from '../../../lib/cart/cartRepository.js';

  export let cart: Cart | null;
  export let emptyText = 'Your cart is empty.';
  export let showImages = true;
  export let compact = false;
  export let busy = false;
  export let onQuantity: (line: CartLine, quantity: number) => void = () => {};
  export let onRemove: (line: CartLine) => void = () => {};
</script>

{#if !cart || cart.items.length === 0}
  <p class="cart-empty">{emptyText}</p>
{:else}
  <ul class="cart-lines" aria-label="Products in your cart">
    {#each cart.items as line (`${line.index_id}:${line.doc_id}`)}
      <CartLineRow {line} currency={cart.currency} showImage={showImages} {compact} {busy}
                   on:quantity={e => onQuantity(line, e.detail)} on:remove={() => onRemove(line)} />
    {/each}
  </ul>
{/if}

<style>
  .cart-lines { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--border, #e5e7eb); }
  .cart-empty { margin: 0; padding: 28px 0; color: var(--text-muted, #6b7280); font-size: 15px; }
</style>
