<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Where checkout stands for this page's store. Payment systems are set up in
  ISP (Payments), never here: keys don't go into a page.
-->
<script lang="ts">
  import { fetchCheckoutReady } from '../../../lib/checkout/checkoutRepository.js';
  import { ISP_UI_URL } from '../../../lib/auth.js';

  export let pageId: string;

  let ready: boolean | null = null;
  $: check(pageId);
  async function check(id: string) { ready = id ? await fetchCheckoutReady(id) : null; }
</script>

<div class="group">
  <span class="group-label">Checkout</span>
  {#if !pageId}
    <p class="note">Save the page first; checkout is set up for its store in ISP.</p>
  {:else if ready === null}
    <p class="hint">Checking…</p>
  {:else if ready}
    <p class="ok">✓ A payment system is connected. The Checkout button sends shoppers to it.</p>
  {:else}
    <p class="note">No payment system is connected for this store, so shoppers see the button turned off.
      <a href={`${ISP_UI_URL}/?view=payments`} target="_blank" rel="noopener">Set up payments in ISP ↗</a></p>
  {/if}
</div>

<style>
  .group { display: flex; flex-direction: column; gap: 6px; }
  .group-label { font-size: 12px; font-weight: 700; color: #374151; }
  .hint { margin: 0; font-size: 11px; color: #6b7280; }
  .ok { margin: 0; font-size: 12px; color: #047857; }
  .note { margin: 0; font-size: 12px; color: #374151; line-height: 1.45; padding: 10px; border: 1px solid #fde68a; background: #fffbeb; border-radius: 8px; }
  .note a { color: #4338ca; }
</style>
