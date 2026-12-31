<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /** Status filter chips: All, Pending, Paid, Failed, Refunded, Needs review, Late payment. */
  import { createEventDispatcher } from 'svelte';
  import { STATUSES, type OrderStatus } from '../lib/orderFilters';

  export let status: OrderStatus;
  const dispatch = createEventDispatcher<{ change: OrderStatus }>();
</script>

<div class="chips" role="group" aria-label="Filter by status">
  {#each STATUSES as [key, label]}
    <button type="button" class:on={status === key} aria-pressed={status === key} on:click={() => dispatch('change', key)}>{label}</button>
  {/each}
</div>

<style>
  .chips { display: flex; gap: 6px; flex-wrap: wrap; }
  button { border: 1px solid var(--border, #ddd); background: none; color: inherit; border-radius: 999px; padding: 4px 12px; font-size: 12px; cursor: pointer; }
  button.on { background: var(--accent, #1a73e8); color: #fff; border-color: transparent; }
</style>
