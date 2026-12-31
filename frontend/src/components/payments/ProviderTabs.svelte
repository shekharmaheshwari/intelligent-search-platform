<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /** One tab per payment provider; a dot marks the one this store is connected with. */
  import { createEventDispatcher } from 'svelte';
  import { PROVIDERS, type ProviderId } from '../../lib/services/payments/providers';

  export let active: ProviderId;
  export let connected: string[] = [];
  const dispatch = createEventDispatcher<{ select: ProviderId }>();
</script>

<div class="tabs" role="tablist" aria-label="Payment providers">
  {#each PROVIDERS as p (p.id)}
    <button type="button" role="tab" aria-selected={active === p.id} class:on={active === p.id} on:click={() => dispatch('select', p.id)}>
      {p.name}
      {#if connected.includes(p.id)}<span class="dot" title="Connected"></span>{/if}
      {#if !p.available}<span class="soon">Planned</span>{/if}
    </button>
  {/each}
</div>

<style>
  .tabs { display: flex; gap: 4px; border-bottom: 1px solid var(--border, #e2e2e2); flex-wrap: wrap; }
  button {
    display: inline-flex; align-items: center; gap: 6px; padding: 10px 16px; margin-bottom: -1px;
    background: none; border: none; border-bottom: 2px solid transparent; color: var(--text-muted, #666);
    font: inherit; font-size: 14px; cursor: pointer;
  }
  button.on { color: inherit; border-bottom-color: var(--accent, #1a73e8); font-weight: 600; }
  .dot { width: 7px; height: 7px; border-radius: 50%; background: #1e8e3e; }
  .soon { font-size: 11px; padding: 1px 6px; border-radius: 999px; background: var(--bg-3, #eee); color: var(--text-muted, #666); font-weight: 400; }
</style>
