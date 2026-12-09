<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->

<script lang="ts">
  /** How to call the pipeline from a storefront. */
  import { API_BASE } from '../../../lib/http';
  import type { PipelineRecord } from '../types';

  export let pipeline: PipelineRecord | null;

  $: base = pipeline ? `${API_BASE}/pipelines/${pipeline.slug}` : '';
  $: firstSource = pipeline?.sources[0]?.index_id ?? 'SOURCE_ID';
  $: request = JSON.stringify({ q: 'wireless charger', tab: 'all', page: 1, per_page: 12, filters: {} }, null, 2);
  $: tabs = pipeline ? [
    ...(pipeline.settings.show_all_tab ? [{ key: 'all', label: 'All', found: 37, error: null }] : []),
    ...pipeline.sources.filter(s => s.enabled).map(s => ({ key: s.index_id, label: s.label, found: 0, error: null })),
  ] : [];
  $: response = JSON.stringify({
    active_tab: 'all', found: 37, page: 1, tabs,
    hits: [{ document: { '…': '…' }, _source: firstSource, _card: { title: '…', price: '…', image: '…' } }],
    facet_counts: [],
  }, null, 2);

  let copied = '';
  async function copy(text: string, what: string) {
    try {
      await navigator.clipboard.writeText(text);
      copied = what;
      setTimeout(() => (copied = ''), 1500);
    } catch { /* clipboard blocked */ }
  }
</script>

<section class="card">
  <h2>One API for all sources</h2>
  {#if !pipeline}
    <p class="lead">Create the pipeline to get its endpoint.</p>
  {:else}
    <p class="lead">
      Set <code>tab</code> to <code>all</code> for every source merged, or to a source id for that tab's page.
      <code>tabs</code> always carries every tab's result count. No login is needed.
    </p>
    <div class="endpoint">
      <code>POST {base}/search/public</code>
      <button on:click={() => copy(`${base}/search/public`, 'url')}>{copied === 'url' ? 'Copied' : 'Copy URL'}</button>
    </div>
    <h3>Request</h3>
    <pre>{request}</pre>
    <h3>Response (shape)</h3>
    <pre>{response}</pre>
    <h3>Tabs for a storefront</h3>
    <div class="endpoint">
      <code>GET {base}/public</code>
      <button on:click={() => copy(`${base}/public`, 'tabs')}>{copied === 'tabs' ? 'Copied' : 'Copy URL'}</button>
    </div>
    <p class="lead">Returns the tab keys and labels and the default tab, without the pipeline's internal settings.</p>
  {/if}
</section>

<style>
  .card { background: var(--bg-2); border: 1px solid var(--border); border-radius: 12px; padding: 20px; display: flex; flex-direction: column; gap: 12px; }
  h2 { margin: 0; font-size: 15px; color: var(--text); }
  h3 { margin: 6px 0 0; font-size: 13px; color: var(--text-2); }
  .lead { margin: 0; font-size: 13px; color: var(--text-4); line-height: 1.5; }
  code { background: var(--bg-3); padding: 1px 6px; border-radius: 4px; font-size: 12px; }
  .endpoint { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .endpoint code { font-size: 13px; padding: 6px 10px; word-break: break-all; }
  .endpoint button { min-height: 30px; padding: 0 12px; border-radius: 8px; border: 1px solid var(--border-2); background: none; color: var(--text-3); font-size: 12px; cursor: pointer; }
  pre { margin: 0; padding: 14px; background: var(--bg); border: 1px solid var(--border); border-radius: 10px; font-size: 12px; line-height: 1.5; overflow-x: auto; color: var(--text-2); }
</style>
