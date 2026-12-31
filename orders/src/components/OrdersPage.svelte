<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /**
   * The Orders app. Holds the filters, loads the matching page of orders and
   * keeps the filters in the URL, so a filtered list can be bookmarked or opened
   * in a new tab. The pieces below only display and report changes.
   */
  import { onMount, tick } from 'svelte';
  import { ordersRepository } from '../lib/ordersRepository';
  import { commerceOn } from '../lib/features';
  import { authRequired, captureTokenFromUrl, ISP_UI_URL } from '../lib/auth';
  import type { Order, Store } from '../lib/orders.types';
  import { fromSearch, toApiQuery, toSearch, withFilter, type OrderQuery } from '../lib/orderFilters';
  import OrdersToolbar from './OrdersToolbar.svelte';
  import OrderStatusChips from './OrderStatusChips.svelte';
  import OrdersTable from './OrdersTable.svelte';
  import OrdersPager from './OrdersPager.svelte';
  import OrderDetail from './OrderDetail.svelte';
  import Receipt from './Receipt.svelte';
  import './orders.css';

  captureTokenFromUrl();                    // the console's link hands over the login; take it before any request
  let query: OrderQuery = fromSearch(window.location.search);
  let stores: Store[] = [];
  let orders: Order[] = [];
  let total = 0;
  let open: Order | null = null;
  let loading = true;
  let error = '';
  let run = 0;
  /** null while asking ISP; false = commerce is off there, so nothing is loaded. */
  let commerce: boolean | null = null;

  async function load() {
    const mine = ++run;                     // a slower earlier answer must not overwrite a newer one
    loading = true; error = '';
    try {
      const page = await ordersRepository.search(toApiQuery(query));
      if (mine !== run) return;
      orders = page.items; total = page.total;
    } catch (e) {
      if (mine === run) error = e instanceof Error ? e.message : String(e);
    }
    if (mine === run) loading = false;
  }

  function change(next: Partial<OrderQuery>) {
    query = withFilter(query, next);
    const search = toSearch(query);
    if (window.location.search !== search) history.replaceState(history.state, '', window.location.pathname + search);
    load();
  }

  async function show(o: Order) {
    try { open = await ordersRepository.get(o.id); } catch (e) { error = e instanceof Error ? e.message : String(e); }
  }

  $: storeName = (id: string) => stores.find(s => s.id === id)?.name || id;

  async function print() {
    await tick();                           // the receipt for the open order is rendered first
    window.print();
  }

  onMount(async () => {
    commerce = await commerceOn();
    if (!commerce) return;
    ordersRepository.listStores().then(s => (stores = s)).catch(() => {});
    load();
  });
</script>

{#if $authRequired}
  <div class="auth-bar" role="alert">
    <strong>Sign in through ISP to see orders.</strong>
    Your ISP session is missing or has expired. Open ISP, then click <em>Orders</em> in the sidebar.
    <a href={ISP_UI_URL} target="_blank" rel="noopener">Open ISP ↗</a>
  </div>
{/if}

{#if commerce === null}
  <div class="orders-page"><p class="muted">Loading…</p></div>
{:else if !commerce}
  <div class="orders-page">
    <header><h2>✦ Orders</h2></header>
    <p class="muted" role="status">Commerce is turned off on this ISP, so there are no orders to show. An administrator can turn it back on by removing <code>COMMERCE_ENABLED=false</code>.</p>
  </div>
{:else}
<div class="orders-page">
  <header>
    <h2>✦ Orders</h2>
    <p class="sub">Payment states change only when the payment system confirms them.</p>
  </header>

  <OrdersToolbar {query} {stores} on:change={e => change(e.detail)} on:refresh={load} />
  <OrderStatusChips status={query.status} on:change={e => change({ status: e.detail })} />
  {#if error}<p class="err" role="alert">{error}</p>{/if}

  <div class="body" class:with-detail={open}>
    <section class="list" aria-busy={loading}>
      {#if loading && !orders.length}
        <p class="muted">Loading…</p>
      {:else if !orders.length}
        <p class="muted">No orders match these filters.</p>
      {:else}
        <OrdersTable {orders} {stores} selectedId={open?.id ?? ''} on:open={e => show(e.detail)} />
        <OrdersPager page={query.page} {total} on:page={e => change({ page: e.detail })} />
      {/if}
    </section>
    {#if open}<OrderDetail order={open} on:close={() => (open = null)} on:print={print} />{/if}
  </div>
</div>
{/if}

{#if open}
  <div class="print-area"><Receipt order={open} storeName={storeName(open.store_id)} /></div>
{/if}

<style>
  .auth-bar { background: #fef7e0; color: #8a5a00; padding: 10px 36px; font-size: 13px; }
  .auth-bar a { color: inherit; margin-left: 6px; }
  .orders-page { max-width: 1400px; margin: 0 auto; padding: 32px 36px 48px; box-sizing: border-box; display: flex; flex-direction: column; gap: 14px; }
  header h2 { margin: 0 0 4px; font-size: 22px; }
  .sub, .muted { color: var(--text-muted, #666); margin: 0; font-size: 13px; }
  .err { color: #b3261e; font-size: 13px; margin: 0; }
  .body { display: grid; grid-template-columns: 1fr; gap: 20px; align-items: start; }
  .body.with-detail { grid-template-columns: minmax(0, 1fr) 380px; }
  .list { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
  @media (max-width: 1000px) { .body.with-detail { grid-template-columns: 1fr; } }
</style>
