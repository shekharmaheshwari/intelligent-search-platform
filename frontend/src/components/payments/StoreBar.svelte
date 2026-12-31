<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /** Pick the store to set up, or add a new one. */
  import { createEventDispatcher } from 'svelte';
  import { ApiError } from '../../lib/http';
  import { paymentRepository } from '../../lib/repository/PaymentRepository';
  import type { Store } from '../../lib/services/payments/payment.types';

  export let stores: Store[];
  export let storeId: string;
  const dispatch = createEventDispatcher<{ select: string; added: Store }>();

  let name = '';
  let error = '';

  async function add() {
    error = '';
    try {
      const s = await paymentRepository.createStore(name.trim());
      name = '';
      dispatch('added', s);
    } catch (e) { error = e instanceof ApiError ? e.messages.join('; ') : String(e); }
  }
</script>

<div class="store-bar">
  <label>Store
    <select class="pay-select" value={storeId} on:change={e => dispatch('select', e.currentTarget.value)}>
      {#each stores as s (s.id)}<option value={s.id}>{s.name}</option>{/each}
    </select>
  </label>
  <form on:submit|preventDefault={add}>
    <input bind:value={name} placeholder="New store name" maxlength="80" aria-label="New store name" />
    <button class="btn-secondary" type="submit" disabled={!name.trim()}>Add store</button>
  </form>
</div>
{#if error}<p class="err" role="alert">{error}</p>{/if}

<style>
  .store-bar { display: flex; gap: 16px; align-items: end; flex-wrap: wrap; }
  label { display: flex; flex-direction: column; gap: 4px; font-size: 13px; }
  form { display: flex; gap: 8px; align-items: stretch; }
  input {
    height: 40px; box-sizing: border-box; padding: 0 12px; min-width: 200px;
    border: 1px solid var(--border-2, #ccc); border-radius: 8px; background: var(--bg-1, #fff);
    color: inherit; font: inherit; font-size: 14px;
  }
  .btn-secondary {
    height: 40px; padding: 0 16px; border-radius: 8px; font: inherit; font-size: 14px; font-weight: 500;
    background: none; color: var(--text-3, #333); border: 1px solid var(--border-2, #ccc); cursor: pointer;
  }
  .btn-secondary:hover:not(:disabled) { background: var(--bg-3, #f0f0f0); }
  .btn-secondary:disabled { opacity: 0.5; cursor: default; }
  .err { color: #b3261e; font-size: 13px; }
</style>
