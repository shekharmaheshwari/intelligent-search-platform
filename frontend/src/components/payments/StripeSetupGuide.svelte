<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /** Step-by-step Stripe setup, shown above the Stripe form. Open until the store is connected. */
  export let open = true;
</script>

<details class="guide" {open}>
  <summary>How to set up Stripe</summary>
  <ol>
    <li>
      <strong>Create a Stripe account</strong> at
      <a href="https://dashboard.stripe.com/register" target="_blank" rel="noopener noreferrer">dashboard.stripe.com ↗</a>
      and keep it in <em>Test mode</em> (toggle at the top of the dashboard). Test mode never charges real money.
    </li>
    <li>
      <strong>Copy the secret key.</strong> In Stripe go to <em>Developers → API keys</em> and copy the
      <em>Secret key</em> (<code>sk_test_…</code>), or create a restricted key (<code>rk_test_…</code>) that can write
      Checkout Sessions. Paste it into <em>Secret key</em> below, set <em>Mode</em> to Test, pick tax, shipping and the
      default currency, then <em>Save</em>.
    </li>
    <li>
      <strong>Add the webhook.</strong> After saving, the webhook URL appears below. In Stripe go to
      <em>Developers → Webhooks → Add endpoint</em>, paste the URL and select the listed events. Copy the endpoint's
      <em>Signing secret</em> (<code>whsec_…</code>) into <em>Webhook signing secret</em> and save again.
      Checkout stays off until this secret is saved.
      <p class="tip">Running ISP on your own computer? Stripe can't reach <code>localhost</code>. Install the
        <a href="https://docs.stripe.com/stripe-cli" target="_blank" rel="noopener noreferrer">Stripe CLI ↗</a>, run
        <code>stripe listen --forward-to &lt;webhook URL&gt;</code>, and use the <code>whsec_…</code> it prints.</p>
    </li>
    <li>
      <strong>Tax and shipping.</strong> <em>Stripe adds tax</em> needs Stripe Tax turned on in the dashboard
      (<em>More → Tax</em>). <em>Stripe shipping rates</em> uses rates you create under
      <em>Product catalog → Shipping rates</em>; paste their ids (<code>shr_…</code>). Stripe then asks shoppers for
      their address; ISP doesn't collect it.
    </li>
    <li>
      <strong>Point indexes at this store</strong> in <em>Indexes</em> at the bottom of this page. A page's cart and
      payments belong to its index's store.
    </li>
    <li>
      <strong>Test a payment.</strong> Open a published page, add items, click <em>Checkout</em> and pay with card
      <code>4242 4242 4242 4242</code>, any future date and any CVC. The order appears in <em>Orders</em> as paid once
      Stripe's webhook arrives.
    </li>
    <li>
      <strong>Go live</strong> when ready: set <em>Mode</em> to Live, paste the live secret key (<code>sk_live_…</code>),
      and add a separate live webhook endpoint with its own signing secret.
    </li>
  </ol>
</details>

<style>
  .guide { border: 1px solid var(--border, #e2e2e2); border-radius: 10px; padding: 12px 18px; margin-bottom: 18px; max-width: 760px; background: var(--bg-2, #fafbfc); font-size: 13px; line-height: 1.55; }
  summary { cursor: pointer; font-weight: 600; font-size: 14px; }
  ol { margin: 12px 0 4px; padding-left: 20px; display: flex; flex-direction: column; gap: 10px; }
  code { font-size: 12px; background: var(--bg-3, #eef0f3); padding: 1px 5px; border-radius: 4px; }
  a { color: var(--accent, #1a73e8); }
  .tip { margin: 6px 0 0; color: var(--text-muted, #666); }
</style>
