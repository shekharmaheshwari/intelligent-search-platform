<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /**
   * Payments → Stripe tab: one store's Stripe connection: mode, write-only keys, and the
   * tax, shipping and stock rules checkout follows. Keys are never shown again
   * once saved; leave a key field empty to keep the saved one.
   */
  import { createEventDispatcher } from 'svelte';
  import { API_BASE, ApiError } from '../../lib/http';
  import { paymentRepository } from '../../lib/repository/PaymentRepository';
  import type { PaymentConnection } from '../../lib/services/payments/payment.types';
  import { formFrom, validate, bodyOf, webhookUrl, needsWebhookSecret } from '../../lib/services/payments/payment.helpers';

  export let storeId: string;
  export let connection: PaymentConnection | null = null;

  const dispatch = createEventDispatcher<{ saved: PaymentConnection }>();
  let form = formFrom(connection);
  let shown = false;
  let errors: string[] = [];
  let saving = false;
  let done = false;
  $: keyHint = form.mode === 'test' ? 'sk_test_…' : 'sk_live_…';

  async function save() {
    done = false;
    errors = validate(form, connection);
    if (errors.length) return;
    saving = true;
    try {
      const body = bodyOf(form, storeId);
      const saved = connection
        ? await paymentRepository.updateConnection(connection.id, {
            name: body.name, mode: body.mode, active: body.active, settings: body.settings, secrets: body.secrets })
        : await paymentRepository.createConnection(body);
      connection = saved;
      form = formFrom(saved);                 // clears the key fields
      done = true;
      dispatch('saved', saved);
    } catch (e) {
      errors = e instanceof ApiError ? e.messages : [String(e)];
    } finally { saving = false; }
  }
</script>

<form class="pay-form" on:submit|preventDefault={save}>
  <div class="row">
    <label>Name <input bind:value={form.name} maxlength="80" /></label>
    <label>Mode
      <select class="pay-select" bind:value={form.mode}><option value="test">Test</option><option value="live">Live</option></select>
    </label>
    <label class="check"><input type="checkbox" bind:checked={form.active} /> Active</label>
  </div>

  <fieldset>
    <legend>Keys</legend>
    <p class="hint">Stored encrypted and never shown again. Leave empty to keep the saved key.</p>
    <label>Secret key {#if connection?.secret_key_saved}<span class="saved">saved</span>{/if}
      {#if shown}<input type="text" bind:value={form.secretKey} autocomplete="off" placeholder={keyHint} />
      {:else}<input type="password" bind:value={form.secretKey} autocomplete="off" placeholder={keyHint} />{/if}
    </label>
    <label>Webhook signing secret {#if connection?.webhook_secret_saved}<span class="saved">saved</span>{/if}
      {#if shown}<input type="text" bind:value={form.webhookSecret} autocomplete="off" placeholder="whsec_…" />
      {:else}<input type="password" bind:value={form.webhookSecret} autocomplete="off" placeholder="whsec_…" />{/if}
    </label>
    <label class="check"><input type="checkbox" bind:checked={shown} /> Show what I type</label>
    {#if !connection}
      <p class="hint">Save first to get the webhook URL for Stripe, then add its signing secret here.</p>
    {:else if needsWebhookSecret(connection)}
      <p class="warn" role="status">Checkout stays off until the webhook signing secret is saved.</p>
    {/if}
    {#if connection?.webhook_path}
      <p class="hint">Webhook endpoint for Stripe (events: checkout.session.completed, checkout.session.async_payment_succeeded,
        checkout.session.async_payment_failed, checkout.session.expired, charge.refunded):</p>
      <code class="url">{webhookUrl(API_BASE, connection.webhook_path)}</code>
    {/if}
  </fieldset>

  <fieldset>
    <legend>Tax</legend>
    <label><input type="radio" bind:group={form.taxMode} value="provider" /> Stripe adds tax (prices exclude tax)</label>
    <label><input type="radio" bind:group={form.taxMode} value="included" /> Prices already include tax</label>
    <label><input type="radio" bind:group={form.taxMode} value="none" /> No tax</label>
  </fieldset>

  <fieldset>
    <legend>Shipping</legend>
    <label><input type="radio" bind:group={form.shippingMode} value="provider" /> Stripe shipping rates</label>
    <label><input type="radio" bind:group={form.shippingMode} value="fixed" /> One fixed rate</label>
    <label><input type="radio" bind:group={form.shippingMode} value="none" /> No shipping</label>
    {#if form.shippingMode === 'provider'}
      <label>Shipping rate ids <input bind:value={form.rateIds} placeholder="shr_…, shr_…" /></label>
    {:else if form.shippingMode === 'fixed'}
      <label>Fixed shipping <input bind:value={form.fixedShipping} inputmode="decimal" /></label>
    {/if}
    {#if form.shippingMode && form.shippingMode !== 'none'}
      <label>Ship to countries <input bind:value={form.countries} placeholder="US, CA, GB" /></label>
    {/if}
  </fieldset>

  <fieldset>
    <legend>Checkout</legend>
    <label>When an item's stock can't be confirmed
      <select class="pay-select" bind:value={form.stockPolicy}>
        <option value="block">Stop checkout</option><option value="allow">Treat it as in stock</option>
      </select>
    </label>
    <p class="hint">Stock counts as confirmed when live stock answers, or the index says it: in_stock / available, a stock / inventory count, or availabilityStatus (In Stock, Out of Stock…).</p>
    <label>Default currency <input bind:value={form.currency} maxlength="3" required /></label>
    <p class="hint">Charged in this currency when your products don't carry one.</p>
  </fieldset>

  {#if errors.length}<ul class="err" role="alert">{#each errors as e}<li>{e}</li>{/each}</ul>{/if}
  {#if done}<p class="ok">Saved.</p>{/if}
  <button class="btn-primary" type="submit" disabled={saving}>{saving ? 'Saving…' : connection ? 'Save changes' : 'Connect Stripe'}</button>
</form>

<style>
  .pay-form { display: flex; flex-direction: column; gap: 14px; max-width: 640px; }
  .row { display: flex; gap: 12px; align-items: end; flex-wrap: wrap; }
  .row label:first-child { flex: 1 1 240px; max-width: 320px; }
  .row label.check { height: 40px; }                /* line the checkbox up with the 40px fields */
  label { display: flex; flex-direction: column; gap: 4px; font-size: 13px; }
  label.check, fieldset > label:has(input[type=radio]) { flex-direction: row; align-items: center; gap: 6px; }
  fieldset { border: 1px solid var(--border, #e2e2e2); border-radius: 8px; padding: 10px 14px; display: flex; flex-direction: column; gap: 8px; }
  legend { font-weight: 600; font-size: 13px; }
  input:not([type=checkbox]):not([type=radio]) {
    height: 40px; box-sizing: border-box; padding: 0 12px; border: 1px solid var(--border-2, #ccc);
    border-radius: 8px; background: var(--bg-1, #fff); color: inherit; font: inherit; font-size: 14px;
  }
  .hint { margin: 0; font-size: 12px; color: var(--text-muted, #666); }
  .saved { font-size: 11px; color: #137333; margin-left: 6px; }
  .url { font-size: 12px; word-break: break-all; background: var(--bg-muted, #f5f5f5); padding: 6px 8px; border-radius: 6px; }
  .err { color: #b3261e; margin: 0; padding-left: 18px; font-size: 13px; }
  .ok { color: #137333; margin: 0; font-size: 13px; }
  .warn { margin: 0; font-size: 12px; color: #8a5a00; background: #fef7e0; padding: 6px 8px; border-radius: 6px; }
  .btn-primary {
    align-self: flex-start; height: 40px; padding: 0 20px; border-radius: 8px; border: none; cursor: pointer;
    background: var(--accent, #5b5bd6); color: #fff; font: inherit; font-size: 14px; font-weight: 600;
  }
  .btn-primary:hover:not(:disabled) { background: var(--accent-hover, #4a4ac4); }
  .btn-primary:disabled { opacity: 0.6; cursor: default; }
</style>
