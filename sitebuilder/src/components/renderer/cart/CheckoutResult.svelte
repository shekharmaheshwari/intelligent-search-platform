<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Back from the payment page. Success: waits for ISP to confirm the payment
  (the payment system tells ISP directly), then shows the order. Cancel: the
  cart is kept. Neither changes the order; they only read its status.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import PdpStoreHeader from '../pdp/PdpStoreHeader.svelte';
  import StoreFooter from '../StoreFooter.svelte';
  import { fetchOrderStatus, type OrderStatus } from '../../../lib/checkout/checkoutRepository.js';
  import { cartHref } from '../../../lib/cartpage/cartLinks.js';
  import { formatMoney, loadCart } from '../../../lib/cart/cartStore.js';
  import { pageStyleTags } from '../../../lib/styles/pageStyleTags.js';
  import type { PageConfig } from '../../../lib/types.js';

  export let config: PageConfig;
  export let pageId: string;
  export let attemptId: string;
  export let kind: 'success' | 'cancel';
  /** From the server: false when ISP has commerce off, so the payment status can't be read. */
  export let commerce = true;

  let order: OrderStatus | null = null;
  let waiting = kind === 'success' && commerce;
  const home = `/p/${encodeURIComponent(pageId)}`;

  onMount(() => {
    if (kind !== 'success' || !attemptId || !commerce) { waiting = false; return; }
    let stop = false, tries = 0;
    const poll = async () => {
      try { order = await fetchOrderStatus(attemptId); } catch { /* not yet */ }
      if (order?.status === 'paid') { waiting = false; loadCart(); return; }
      if (!stop && ++tries < 20) setTimeout(poll, 1500); else waiting = false;
    };
    poll();
    return () => { stop = true; };
  });
</script>

{@html pageStyleTags(config, null)}
<div class="result-store isp-page">
  <PdpStoreHeader {config} cart homeHref={home} />
  <main class="result">
    {#if !commerce && kind === 'success'}
      <h1>Thank you!</h1>
      <p>Payment status is temporarily unavailable. If you completed payment, please don't pay again — the store will confirm your order.</p>
      <a class="btn" href={home}>Continue shopping</a>
    {:else if !commerce}
      <h1>Checkout is unavailable right now</h1>
      <p>If you already paid, you don't need to pay again — the store will confirm your order.</p>
      <a class="btn" href={home}>Continue shopping</a>
    {:else if kind === 'cancel'}
      <h1>Checkout cancelled</h1>
      <p>Your cart is saved, so you can check out whenever you're ready.</p>
      <a class="btn" href={cartHref(pageId)}>Back to cart</a>
    {:else if order?.status === 'paid'}
      <h1>Thank you!</h1>
      <p>Payment received. Your order number is <strong>{order.order_id}</strong>
        ({formatMoney(order.total_minor, order.currency)}).</p>
      <a class="btn" href={home}>Continue shopping</a>
    {:else if waiting}
      <h1>Thank you!</h1>
      <p aria-live="polite">We're confirming your payment…</p>
    {:else}
      <h1>Thank you!</h1>
      <p>Your payment is being confirmed. This can take a few minutes; you don't need to pay again.</p>
      <a class="btn" href={home}>Continue shopping</a>
    {/if}
  </main>
  <StoreFooter {config} />
</div>

<style>
  .result-store { min-height: 100vh; display: flex; flex-direction: column; background: var(--bg, #f7f7f9); color: var(--text, #111827); font-family: var(--font, system-ui, sans-serif); }
  .result { flex: 1; max-width: 640px; width: 100%; margin: 0 auto; padding: 64px 24px; display: flex; flex-direction: column; gap: 16px; text-align: center; align-items: center; }
  h1 { font-size: 28px; }
  p { color: var(--text-muted, #4b5563); line-height: 1.5; }
  .btn { padding: 12px 22px; border-radius: var(--radius-btn, 10px); background: var(--accent, #6366f1); color: #fff; text-decoration: none; font-weight: 600; }
</style>
