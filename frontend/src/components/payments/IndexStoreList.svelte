<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /** Which store each index belongs to; a page's cart and payments follow its index's store. */
  import { createEventDispatcher } from 'svelte';
  import { ApiError } from '../../lib/http';
  import { paymentRepository } from '../../lib/repository/PaymentRepository';
  import type { Store } from '../../lib/services/payments/payment.types';

  export let stores: Store[] = [];
  export let indexes: { id: string; name?: string }[] = [];

  const dispatch = createEventDispatcher<{ moved: void }>();
  let error = '';

  $: storeOf = Object.fromEntries(stores.flatMap(s => s.index_ids.map(i => [i, s.id])));

  async function move(indexId: string, storeId: string) {
    error = '';
    try { await paymentRepository.moveIndex(indexId, storeId); dispatch('moved'); }
    catch (e) { error = e instanceof ApiError ? e.messages.join('; ') : String(e); dispatch('moved'); }
  }
</script>

<table class="idx">
  <thead><tr><th>Index</th><th>Store</th></tr></thead>
  <tbody>
    {#each indexes as ix (ix.id)}
      <tr>
        <td>{ix.name || ix.id}</td>
        <td>
          <select class="pay-select" aria-label={`Store for ${ix.name || ix.id}`} value={storeOf[ix.id] ?? 'default'}
                  on:change={e => move(ix.id, e.currentTarget.value)}>
            {#each stores as s (s.id)}<option value={s.id}>{s.name}</option>{/each}
          </select>
        </td>
      </tr>
    {/each}
  </tbody>
</table>
{#if error}<p class="err" role="alert">{error}</p>{/if}

<style>
  .idx { border-collapse: collapse; font-size: 14px; min-width: 480px; }
  th, td { text-align: left; padding: 8px 12px; border-bottom: 1px solid var(--border, #eee); vertical-align: middle; }
  th { font-size: 13px; font-weight: 600; color: var(--text-6, #555); }
  select { min-width: 200px; }
  .err { color: #b3261e; font-size: 13px; }
</style>
