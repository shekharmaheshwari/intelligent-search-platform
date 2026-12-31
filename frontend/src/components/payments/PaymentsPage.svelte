<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /**
   * Sidebar → Payments: its own page in the main area. Pick a store, then set up
   * a payment provider in its tab (Stripe today; UPI, Shopify Payments and others
   * per country later), and choose which store each index sells through.
   */
  import { onMount } from 'svelte';
  import { api } from '../../lib/api';
  import { paymentRepository } from '../../lib/repository/PaymentRepository';
  import type { Store, PaymentConnection } from '../../lib/services/payments/payment.types';
  import { providerById, startProvider, type ProviderId } from '../../lib/services/payments/providers';
  import StoreBar from './StoreBar.svelte';
  import ProviderTabs from './ProviderTabs.svelte';
  import StripeConnectionForm from './StripeConnectionForm.svelte';
  import StripeSetupGuide from './StripeSetupGuide.svelte';
  import PlannedProvider from './PlannedProvider.svelte';
  import IndexStoreList from './IndexStoreList.svelte';
  import './payments.css';

  let stores: Store[] = [];
  let indexes: { id: string; name?: string }[] = [];
  let storeId = 'default';
  let connections: PaymentConnection[] = [];
  let provider: ProviderId = 'stripe';
  let loaded = false;
  let error = '';

  async function loadStores() {
    stores = await paymentRepository.listStores();
    if (!stores.some(s => s.id === storeId)) storeId = stores[0]?.id ?? 'default';
  }

  async function loadConnections(id: string) {
    loaded = false;
    connections = await paymentRepository.listConnections(id).catch(() => []);
    provider = startProvider(connections.map(c => c.provider));
    loaded = true;
  }

  function saved(c: PaymentConnection) {
    connections = [...connections.filter(x => x.id !== c.id), c];
  }

  onMount(async () => {
    try {
      await loadStores();
      indexes = (await api.listIndexes()).map((i: { id: string; name?: string }) => ({ id: i.id, name: i.name }));
    } catch (e) { error = String(e); }
  });

  $: loadConnections(storeId);
  $: connected = connections.map(c => c.provider);
  $: current = connections.filter(c => c.provider === provider);
  $: connection = current.find(c => c.active) ?? current[0] ?? null;
  $: info = providerById(provider);
</script>

<div class="payments-page">
  <header>
    <h2>Payments</h2>
    <p class="sub">Checkout sends shoppers to the store's payment provider. Pick the one that works where you sell, and start in test mode.</p>
  </header>

  <StoreBar {stores} {storeId} on:select={e => (storeId = e.detail)} on:added={async e => { await loadStores(); storeId = e.detail.id; }} />
  {#if error}<p class="err" role="alert">{error}</p>{/if}

  <section class="provider">
    <ProviderTabs active={provider} {connected} on:select={e => (provider = e.detail)} />
    <p class="where">{info.name}: {info.regions} · {info.methods}</p>
    {#if loaded}
      {#if provider === 'stripe'}
        {#key storeId}<StripeSetupGuide open={!connection?.webhook_secret_saved} /><StripeConnectionForm {storeId} {connection} on:saved={e => saved(e.detail)} />{/key}
      {:else}
        <PlannedProvider provider={info} />
      {/if}
    {/if}
  </section>

  <section>
    <h3>Indexes</h3>
    <p class="sub">A page's cart and payments belong to its index's store.</p>
    <IndexStoreList {stores} {indexes} on:moved={loadStores} />
  </section>
</div>

<style>
  .payments-page { padding: 32px 36px 48px; max-width: 1100px; box-sizing: border-box; display: flex; flex-direction: column; gap: 20px; }
  h2 { margin: 0 0 4px; font-size: 22px; }
  h3 { margin: 0 0 4px; font-size: 16px; }
  .sub { color: var(--text-muted, #666); margin: 0 0 8px; font-size: 13px; }
  .where { color: var(--text-muted, #666); font-size: 12px; margin: 10px 0 14px; }
  .err { color: #b3261e; font-size: 13px; margin: 0; }
</style>
