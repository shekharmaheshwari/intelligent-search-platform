<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /** Tab body for a provider that can't be connected yet. */
  import type { PaymentProvider } from '../../lib/services/payments/providers';
  export let provider: PaymentProvider;
</script>

<div class="planned">
  <h4>{provider.name} is planned</h4>
  <p>Shoppers in <strong>{provider.regions}</strong> will be able to pay with {provider.methods}.</p>
  <p class="muted">It can't be connected yet. Use Stripe for now, or follow the project for updates.</p>
</div>

<style>
  .planned { border: 1px dashed var(--border-2, #ccc); border-radius: 10px; padding: 20px 24px; max-width: 640px; }
  h4 { margin: 0 0 8px; }
  p { margin: 0 0 6px; font-size: 14px; }
  .muted { color: var(--text-muted, #666); font-size: 13px; }
</style>
