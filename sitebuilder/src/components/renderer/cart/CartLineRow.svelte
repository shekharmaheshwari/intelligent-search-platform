<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  One product in the cart: image, title, unit price, quantity −/+, line total
  and Remove. It only reports what the shopper asked for; the page changes the cart.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import { formatMoney } from '../../../lib/cart/cartStore.js';
  import type { CartLine } from '../../../lib/cart/cartRepository.js';

  export let line: CartLine;
  export let currency: string;
  export let showImage = true;
  export let compact = false;
  export let busy = false;

  const dispatch = createEventDispatcher<{ quantity: number; remove: void }>();
</script>

<li class="cart-line" class:compact>
  {#if showImage}
    {#if line.image}<img class="cart-line-img" src={line.image} alt="" loading="lazy" />{:else}<span class="cart-line-img ph" aria-hidden="true">📦</span>{/if}
  {/if}
  <div class="cart-line-main">
    {#if line.url}<a class="cart-line-title" href={line.url}>{line.title}</a>{:else}<span class="cart-line-title">{line.title}</span>{/if}
    {#if !compact}<span class="cart-line-unit">{formatMoney(line.unit_price_cents, currency)} each</span>{/if}
    <div class="cart-line-actions">
      <div class="qty" role="group" aria-label="Quantity of {line.title}">
        <button type="button" aria-label="Decrease" disabled={busy} on:click={() => dispatch('quantity', line.quantity - 1)}>−</button>
        <span aria-live="polite">{line.quantity}</span>
        <button type="button" aria-label="Increase" disabled={busy || line.quantity >= 99} on:click={() => dispatch('quantity', line.quantity + 1)}>+</button>
      </div>
      <button type="button" class="remove" disabled={busy} on:click={() => dispatch('remove')}>Remove</button>
    </div>
  </div>
  <strong class="cart-line-total">{formatMoney(line.line_total_cents, currency)}</strong>
</li>

<style>
  .cart-line { display: grid; grid-template-columns: auto 1fr auto; gap: 14px; align-items: start; padding: 16px 0; border-bottom: 1px solid var(--border, #e5e7eb); }
  .cart-line.compact { padding: 10px 0; gap: 10px; }
  .cart-line-img { width: 84px; height: 84px; object-fit: cover; border-radius: 8px; background: var(--surface-2, #f3f4f6); }
  .compact .cart-line-img { width: 52px; height: 52px; }
  .ph { display: flex; align-items: center; justify-content: center; font-size: 26px; }
  .cart-line-main { display: flex; flex-direction: column; gap: 6px; min-width: 0; grid-column: span 1; }
  .cart-line:not(:has(.cart-line-img)) { grid-template-columns: 1fr auto; }
  .cart-line-title { font-weight: 600; color: var(--text, #111827); text-decoration: none; font-size: var(--pdp-font-size, 15px); }
  a.cart-line-title:hover { text-decoration: underline; }
  .cart-line-unit { font-size: 13px; color: var(--text-muted, #6b7280); }
  .cart-line-actions { display: flex; align-items: center; gap: 14px; }
  .qty { display: inline-flex; align-items: center; border: 1px solid var(--border, #d1d5db); border-radius: 8px; overflow: hidden; }
  .qty button { width: 30px; height: 30px; border: none; background: var(--surface, #fff); cursor: pointer; font-size: 16px; color: inherit; }
  .qty button:disabled { opacity: .4; cursor: default; }
  .qty span { min-width: 30px; text-align: center; font-size: 14px; }
  .remove { border: none; background: none; padding: 0; color: var(--text-muted, #6b7280); font-size: 13px; cursor: pointer; text-decoration: underline; }
  .cart-line-total { font-size: 15px; white-space: nowrap; }
</style>
