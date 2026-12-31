<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The Checkout button. It only asks the page to start checkout; while that
  runs it says so, and it shows the reason when checkout can't start.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';

  export let label = 'Checkout';
  export let disabled = false;
  /** Why it can't be used, shown under it (e.g. checkout not set up). */
  export let reason = '';
  export let busy = false;
  export let error = '';

  const dispatch = createEventDispatcher<{ checkout: void }>();
</script>

<div class="checkout">
  <button type="button" class="checkout-btn" disabled={disabled || busy} aria-busy={busy} on:click={() => dispatch('checkout')}>
    {busy ? 'Starting checkout…' : label}
  </button>
  {#if error}<p class="checkout-err" role="alert">{error}</p>{:else if reason}<p class="checkout-reason">{reason}</p>{/if}
</div>

<style>
  .checkout { display: flex; flex-direction: column; gap: 6px; }
  .checkout-btn { width: 100%; min-height: 48px; border: none; border-radius: var(--radius-btn, 10px); background: var(--accent, #6366f1);
                  color: #fff; font-size: var(--pdp-font-size, 16px); font-weight: 700; cursor: pointer; }
  .checkout-btn:hover:not(:disabled) { filter: brightness(1.05); }
  .checkout-btn:disabled { opacity: .55; cursor: not-allowed; }
  .checkout-err { margin: 0; font-size: 13px; color: #dc2626; }
  .checkout-reason { margin: 0; font-size: 12px; color: var(--text-muted, #6b7280); }
</style>
