<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /** The orders list. Click a row to open it. */
  import { createEventDispatcher } from 'svelte';
  import type { Order, Store } from '../lib/orders.types';
  import { formatMinor as money } from '../lib/money';
  import { badgesOf, badgeLabel } from '../lib/orderBadges';

  export let orders: Order[];
  export let stores: Store[] = [];
  export let selectedId = '';
  const dispatch = createEventDispatcher<{ open: Order }>();

  $: storeName = (id: string) => stores.find(s => s.id === id)?.name || id;
  // Lists come without lines; the API counts the units for us.
  const items = (o: Order) => o.item_count ?? o.lines.reduce((n, l) => n + l.quantity, 0);
</script>

<table class="orders">
  <thead><tr><th>Placed</th><th>Order</th><th>Store</th><th class="num">Items</th><th class="num">Total</th><th>Status</th></tr></thead>
  <tbody>
    {#each orders as o (o.id)}
      <tr class:sel={selectedId === o.id} on:click={() => dispatch('open', o)}>
        <td>{o.created_at ? new Date(o.created_at).toLocaleString() : ''}</td>
        <td><button type="button" class="link" on:click|stopPropagation={() => dispatch('open', o)}>{o.id}</button></td>
        <td>{storeName(o.store_id)}</td>
        <td class="num">{items(o)}</td>
        <td class="num">{money(o.total, o.currency)}</td>
        <td>{#each badgesOf(o) as b}<span class="ord-badge {b}">{badgeLabel(b)}</span>{/each}</td>
      </tr>
    {/each}
  </tbody>
</table>

<style>
  .orders { border-collapse: collapse; width: 100%; font-size: 13px; }
  th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border, #eee); }
  th { font-weight: 600; color: var(--text-muted, #666); font-size: 12px; }
  .num { text-align: right; }
  tbody tr { cursor: pointer; }
  tbody tr:hover { background: var(--bg-muted, #f8f9fb); }
  tr.sel { background: var(--bg-muted, #f5f8ff); }
  .link { background: none; border: none; color: var(--accent, #1a73e8); cursor: pointer; font: inherit; padding: 0; }
</style>
