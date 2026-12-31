<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Cart icon for the page header: item count, and a small cart panel to change
  quantities or remove items, and a link to the cart page.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { cart, cartOpen, loadCart, changeQuantity, removeFromCart, formatMoney } from '../../lib/cart/cartStore.js';
  import { cartHrefFromPath } from '../../lib/cartpage/cartLinks.js';

  let error = '';
  let root: HTMLElement;
  /** The cart page; '' in the builder preview or off a published page. */
  let cartPage = '';

  onMount(() => {
    cartPage = cartHrefFromPath(window.location.pathname);
    loadCart();
    const close = (e: MouseEvent) => { if ($cartOpen && root && !root.contains(e.target as Node)) cartOpen.set(false); };
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') cartOpen.set(false); };
    document.addEventListener('click', close);
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('click', close); document.removeEventListener('keydown', onKey); };
  });

  async function run(fn: () => Promise<void>) {
    error = '';
    try { await fn(); } catch (e) { error = e instanceof Error ? e.message : 'Could not update the cart'; }
  }

  $: count = $cart?.item_count ?? 0;
  $: currency = $cart?.currency ?? '';
</script>

<div class="cart" bind:this={root}>
  <button type="button" class="cart-btn" aria-label="Cart, {count} {count === 1 ? 'item' : 'items'}"
          aria-expanded={$cartOpen} on:click|stopPropagation={() => cartOpen.update(o => !o)}>
    <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" fill="none" stroke="currentColor"
         stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <circle cx="9" cy="20" r="1.4" /><circle cx="18" cy="20" r="1.4" />
      <path d="M2.5 3.5h2.6l2.4 11.2a1.6 1.6 0 0 0 1.6 1.3h8.4a1.6 1.6 0 0 0 1.6-1.2l1.6-6.8H6" />
    </svg>
    {#if count > 0}<span class="cart-count">{count > 99 ? '99+' : count}</span>{/if}
  </button>

  {#if $cartOpen}
    <div class="cart-panel" role="dialog" aria-label="Cart">
      {#if !$cart || $cart.items.length === 0}
        <p class="cart-empty">Your cart is empty.</p>
      {:else}
        <ul class="cart-lines">
          {#each $cart.items as line (`${line.index_id}:${line.doc_id}`)}
            <li class="cart-line">
              {#if line.image}<img src={line.image} alt="" loading="lazy" />{:else}<span class="ph">📦</span>{/if}
              <div class="line-body">
                {#if line.url}<a class="line-title" href={line.url} target="_blank" rel="noopener noreferrer">{line.title}</a>
                {:else}<span class="line-title">{line.title}</span>{/if}
                <div class="line-row">
                  <div class="qty" role="group" aria-label="Quantity of {line.title}">
                    <button type="button" aria-label="Decrease" on:click={() => run(() => changeQuantity(line.index_id, line.doc_id, -1))}>−</button>
                    <span>{line.quantity}</span>
                    <button type="button" aria-label="Increase" disabled={line.quantity >= 99}
                            on:click={() => run(() => changeQuantity(line.index_id, line.doc_id, 1))}>+</button>
                  </div>
                  <span class="line-total">{formatMoney(line.line_total_cents, currency)}</span>
                </div>
                <button type="button" class="line-remove" on:click={() => run(() => removeFromCart(line.index_id, line.doc_id))}>Remove</button>
              </div>
            </li>
          {/each}
        </ul>
        <div class="cart-sub"><span>Subtotal</span><strong>{formatMoney($cart.subtotal_cents, currency)}</strong></div>
        <p class="cart-note">Tax and shipping are calculated at checkout.</p>
        {#if cartPage}<a class="cart-view" href={cartPage}>View cart</a>{/if}
      {/if}
      {#if error}<p class="cart-err" role="alert">{error}</p>{/if}
    </div>
  {/if}
</div>

<style>
  .cart { position: relative; display: flex; align-items: center; }
  .cart-btn { position: relative; display: flex; padding: 6px; border: none; background: none;
              color: var(--nav-fg, #111827); cursor: pointer; border-radius: 8px; }
  .cart-btn:hover { background: color-mix(in srgb, var(--nav-fg, #111827) 8%, transparent); }
  .cart-count { position: absolute; top: -2px; right: -4px; min-width: 18px; height: 18px; padding: 0 5px;
                border-radius: 999px; background: var(--accent, #6366f1); color: #fff;
                font-size: 11px; font-weight: 700; line-height: 18px; text-align: center; }
  .cart-panel { position: absolute; top: calc(100% + 8px); right: 0; z-index: 50; width: 340px; max-width: 92vw;
                max-height: 70vh; overflow-y: auto; padding: 14px; background: var(--surface, #fff);
                color: var(--text, #111827); border: 1px solid var(--border, #e7e7ec); border-radius: 12px;
                box-shadow: 0 16px 40px #11182722; text-align: left; }
  .cart-view { display: block; margin-top: 10px; padding: 10px; border-radius: 8px; background: var(--accent, #6366f1);
               color: #fff; font-size: 14px; font-weight: 600; text-align: center; text-decoration: none; }
  .cart-empty { margin: 8px 0; font-size: 13px; color: var(--text-muted, #6b7280); }
  .cart-lines { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 12px; }
  .cart-line { display: flex; gap: 10px; }
  .cart-line img, .ph { width: 56px; height: 56px; flex-shrink: 0; border-radius: 8px; object-fit: cover;
                        background: var(--surface-sunken, #f6f6f8); display: flex; align-items: center; justify-content: center; }
  .line-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
  .line-title { font-size: 13px; font-weight: 600; color: inherit; text-decoration: none;
                overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .line-row { display: flex; align-items: center; justify-content: space-between; }
  .qty { display: inline-flex; align-items: center; border: 1px solid var(--border, #e7e7ec); border-radius: 6px; }
  .qty button { width: 26px; height: 24px; border: none; background: none; cursor: pointer; font-size: 14px; color: inherit; }
  .qty button:disabled { opacity: 0.35; cursor: not-allowed; }
  .qty span { min-width: 22px; text-align: center; font-size: 12px; }
  .line-total { font-size: 13px; font-weight: 600; }
  .line-remove { align-self: flex-start; padding: 0; border: none; background: none; cursor: pointer;
                 font-size: 11px; color: var(--text-muted, #6b7280); text-decoration: underline; }
  .cart-sub { display: flex; justify-content: space-between; margin-top: 14px; padding-top: 12px;
              border-top: 1px solid var(--border, #e7e7ec); font-size: 14px; }
  .cart-note { margin: 6px 0 0; font-size: 11px; color: var(--text-muted, #6b7280); }
  .cart-err { margin: 8px 0 0; font-size: 12px; color: #b91c1c; }
</style>
