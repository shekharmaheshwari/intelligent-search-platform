<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /** A printable receipt for one order. Hidden on screen; shown only when printing (see orders.css). */
  import type { Order } from '../lib/orders.types';
  import { formatMinor } from '../lib/money';
  import { badgesOf, badgeLabel, isPaid } from '../lib/orderBadges';

  export let order: Order;
  export let storeName = '';
  $: m = (v: number) => formatMinor(v, order.currency);
</script>

<article class="receipt" aria-hidden="true">
  <header>
    <h1>{storeName || order.store_id}</h1>
    <p>{isPaid(order) ? 'Receipt' : 'Order summary · NOT PAID'} · Order {order.id}</p>
    <p>{order.created_at ? new Date(order.created_at).toLocaleString() : ''} · {badgesOf(order).map(badgeLabel).join(', ')}</p>
  </header>
  <table>
    <thead><tr><th>Item</th><th class="num">Qty</th><th class="num">Price</th><th class="num">Amount</th></tr></thead>
    <tbody>
      {#each order.lines as l (l.line_id)}
        <tr><td>{l.title || l.doc_id}</td><td class="num">{l.quantity}</td><td class="num">{m(l.unit_price)}</td><td class="num">{m(l.unit_price * l.quantity)}</td></tr>
      {/each}
    </tbody>
  </table>
  <dl>
    <dt>Items</dt><dd>{m(order.items_amount)}</dd>
    {#if order.discount}<dt>Discount</dt><dd>−{m(order.discount)}</dd>{/if}
    {#if order.tax_added}<dt>Tax</dt><dd>{m(order.tax_added)}</dd>{/if}
    {#if order.shipping}<dt>Shipping</dt><dd>{m(order.shipping)}</dd>{/if}
    <dt class="total">{isPaid(order) ? 'Total paid' : 'Total due'}</dt><dd class="total">{m(order.provider_total ?? order.total)}</dd>
    {#if order.tax_included}<dt>Includes tax</dt><dd>{m(order.tax_included)}</dd>{/if}
  </dl>
  {#if order.provider_payment_id}<p class="ref">Payment reference {order.provider_payment_id}</p>{/if}
</article>

<style>
  .receipt { font: 12pt/1.4 system-ui, sans-serif; color: #000; }
  h1 { font-size: 18pt; margin: 0 0 4px; }
  header p { margin: 0; color: #444; }
  table { width: 100%; border-collapse: collapse; margin: 16px 0; }
  th, td { text-align: left; padding: 6px 0; border-bottom: 1px solid #ccc; }
  .num, dd { text-align: right; }
  dl { display: grid; grid-template-columns: 1fr auto; gap: 4px 24px; margin: 0 0 0 auto; max-width: 320px; }
  dd { margin: 0; }
  .total { font-weight: 700; border-top: 1px solid #000; padding-top: 4px; }
  .ref { margin-top: 16px; color: #444; font-size: 10pt; }
</style>
