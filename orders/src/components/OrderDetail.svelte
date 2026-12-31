<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /** One order: lines at the price paid, the totals breakdown, and why it needs review. */
  import { createEventDispatcher } from 'svelte';
  import type { Order } from '../lib/orders.types';
  import { formatMinor as money } from '../lib/money';
  import { paymentLink } from '../lib/orderFilters';

  export let order: Order;
  const dispatch = createEventDispatcher<{ close: void; print: void }>();
  $: m = (v: number) => money(v, order.currency);
  $: link = paymentLink(order);
</script>

<aside class="detail" aria-label="Order detail">
  <header>
    <h4>{order.id}</h4>
    <div class="actions">
      <button type="button" class="ord-btn" on:click={() => dispatch('print')}>{order.payment_status === 'paid' ? 'Print receipt' : 'Print summary'}</button>
      <button type="button" class="close" aria-label="Close" on:click={() => dispatch('close')}>×</button>
    </div>
  </header>
  {#if order.needs_review}<p class="warn">Needs review: {order.review_reason || 'totals did not match'}</p>{/if}
  {#if order.payment_status === 'authorized'}<p class="warn">Checkout finished, but the payment hasn't arrived yet (for example a bank debit still settling). Don't fulfil until it shows as paid.</p>{/if}
  {#if order.late_payment}<p class="warn">Paid after the checkout was closed; check before fulfilling.</p>{/if}
  <p class="muted">Payment: {order.payment_status} · Checkout: {order.attempt_status || '—'} · Page {order.page_id}{#if order.cart_id} · Cart {order.cart_id.slice(0, 8)}{/if}</p>
  {#if order.provider_payment_id}
    <p class="muted">Stripe payment <code>{order.provider_payment_id}</code>
      {#if link}· <a href={link} target="_blank" rel="noopener noreferrer">Open in Stripe ↗</a>{/if}</p>
  {/if}

  <table>
    <tbody>
      {#each order.lines as l (l.line_id)}
        <tr><td>{l.title || l.doc_id}</td><td>× {l.quantity}</td><td class="num">{m(l.unit_price * l.quantity)}</td></tr>
      {/each}
    </tbody>
  </table>

  <dl>
    <dt>Items</dt><dd>{m(order.items_amount)}</dd>
    {#if order.discount}<dt>Discount</dt><dd>−{m(order.discount)}</dd>{/if}
    {#if order.tax_included}<dt>Tax (included)</dt><dd>{m(order.tax_included)}</dd>{/if}
    {#if order.tax_added}<dt>Tax</dt><dd>{m(order.tax_added)}</dd>{/if}
    {#if order.shipping}<dt>Shipping</dt><dd>{m(order.shipping)}</dd>{/if}
    <dt class="total">Total</dt><dd class="total">{m(order.total)}</dd>
    {#if order.provider_total !== null && order.provider_total !== order.total}
      <dt>Charged by provider</dt><dd>{m(order.provider_total)}</dd>
    {/if}
  </dl>
</aside>

<style>
  .detail { border: 1px solid var(--border, #e2e2e2); border-radius: 8px; padding: 12px 16px; font-size: 13px; position: sticky; top: 16px; }
  code { font-size: 12px; word-break: break-all; }
  a { color: var(--accent, #1a73e8); }
  header { display: flex; justify-content: space-between; align-items: center; }
  .actions { display: flex; gap: 6px; align-items: center; }
  .close { background: none; border: none; font-size: 18px; cursor: pointer; color: inherit; }
  h4 { margin: 0; }
  .warn { background: #fef7e0; color: #8a5a00; padding: 6px 10px; border-radius: 6px; }
  .muted { color: var(--text-muted, #666); }
  table { width: 100%; border-collapse: collapse; margin: 8px 0; }
  td { padding: 4px 0; }
  .num, dd { text-align: right; }
  dl { display: grid; grid-template-columns: 1fr auto; gap: 4px 16px; margin: 0; }
  dd { margin: 0; }
  .total { font-weight: 600; }
</style>
