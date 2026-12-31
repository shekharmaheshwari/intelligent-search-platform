<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The order summary: item count and subtotal. Tax and shipping are worked out
  at checkout, so they're not totalled here.
-->
<script lang="ts">
  import { formatMoney } from '../../../lib/cart/cartStore.js';
  import type { Cart } from '../../../lib/cart/cartRepository.js';

  export let cart: Cart | null;

  $: count = cart?.item_count ?? 0;
</script>

<section class="cart-summary" aria-label="Order summary">
  <h2>Order summary</h2>
  <div class="line"><span>Items</span><span>{count}</span></div>
  <div class="line total"><span>Subtotal</span><strong>{formatMoney(cart?.subtotal_cents ?? 0, cart?.currency ?? '')}</strong></div>
  <p class="note">Tax and shipping are calculated at checkout.</p>
</section>

<style>
  .cart-summary { display: flex; flex-direction: column; gap: 10px; }
  h2 { margin: 0 0 4px; font-size: 17px; }
  .line { display: flex; justify-content: space-between; font-size: var(--pdp-font-size, 14px); color: var(--pdp-color, inherit); }
  .total { padding-top: 10px; border-top: 1px solid var(--border, #e5e7eb); font-size: 16px; }
  .note { margin: 0; font-size: 12px; color: var(--text-muted, #6b7280); }
</style>
