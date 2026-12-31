<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /** "51–100 of 230" with previous / next. */
  import { createEventDispatcher } from 'svelte';
  import { PAGE_SIZE, pageCount } from '../lib/orderFilters';

  export let page: number;
  export let total: number;
  const dispatch = createEventDispatcher<{ page: number }>();

  $: pages = pageCount(total);
  $: first = total ? (page - 1) * PAGE_SIZE + 1 : 0;
  $: last = Math.min(page * PAGE_SIZE, total);
</script>

<nav class="pager" aria-label="Pages">
  <span>{first}–{last} of {total}</span>
  <button type="button" class="ord-btn" disabled={page <= 1} on:click={() => dispatch('page', page - 1)}>Previous</button>
  <button type="button" class="ord-btn" disabled={page >= pages} on:click={() => dispatch('page', page + 1)}>Next</button>
</nav>

<style>
  .pager { display: flex; gap: 8px; align-items: center; justify-content: flex-end; font-size: 13px; color: var(--text-muted, #666); }
  span { margin-right: 4px; }
</style>
