<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /** Search box, store, date range and sort. Sends each change up; owns no filter state itself. */
  import { createEventDispatcher, onDestroy } from 'svelte';
  import type { Store } from '../lib/orders.types';
  import { RANGES, SORTS, type OrderQuery } from '../lib/orderFilters';

  export let query: OrderQuery;
  export let stores: Store[] = [];
  const dispatch = createEventDispatcher<{ change: Partial<OrderQuery>; refresh: void }>();

  let text = query.q;
  let timer: ReturnType<typeof setTimeout> | undefined;
  function typed() {
    clearTimeout(timer);
    timer = setTimeout(() => { if (text !== query.q) dispatch('change', { q: text }); }, 300);
  }
  onDestroy(() => clearTimeout(timer));

  const pick = (key: keyof OrderQuery) => (e: Event) => dispatch('change', { [key]: (e.currentTarget as HTMLInputElement).value });
</script>

<div class="bar">
  <input class="ord-input search" type="search" placeholder="Order number, product or Stripe payment id"
    aria-label="Search orders" maxlength="100" bind:value={text} on:input={typed} />
  <select class="pay-select" aria-label="Store" value={query.store} on:change={pick('store')}>
    <option value="">All stores</option>
    {#each stores as s (s.id)}<option value={s.id}>{s.name}</option>{/each}
  </select>
  <select class="pay-select" aria-label="Date range" value={query.range} on:change={pick('range')}>
    {#each RANGES as [key, label]}<option value={key}>{label}</option>{/each}
  </select>
  {#if query.range === 'custom'}
    <input class="ord-input" type="date" aria-label="From" value={query.since} max={query.until || undefined} on:change={pick('since')} />
    <input class="ord-input" type="date" aria-label="To" value={query.until} min={query.since || undefined} on:change={pick('until')} />
  {/if}
  <select class="pay-select" aria-label="Sort" value={query.sort} on:change={pick('sort')}>
    {#each SORTS as [key, label]}<option value={key}>{label}</option>{/each}
  </select>
  <button type="button" class="ord-btn" on:click={() => dispatch('refresh')}>Refresh</button>
</div>

<style>
  .bar { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
  .search { flex: 1 1 280px; min-width: 220px; }
  .bar :global(.pay-select) { height: 36px; }
</style>
