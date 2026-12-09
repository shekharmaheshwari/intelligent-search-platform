<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->

<script lang="ts">
  /** Try the saved pipeline: the same tabs and cards a storefront shows. */
  import { pipelineRepository } from '../PipelineRepository';
  import { ApiError } from '../../../lib/http';
  import { cardText } from '../cardMapping';
  import type { PipelineRecord, PipelineSearchResponse } from '../types';

  export let pipeline: PipelineRecord | null;
  export let dirty = false;

  let q = '';
  let tab: string | null = null;
  let result: PipelineSearchResponse | null = null;
  let error = '';
  let busy = false;

  $: labels = new Map((pipeline?.sources ?? []).map(s => [s.index_id, s.label]));

  async function run(nextTab: string | null = tab) {
    if (!pipeline) return;
    busy = true;
    error = '';
    try {
      result = await pipelineRepository.search(pipeline.slug, { q: q.trim() || '*', tab: nextTab, per_page: 12 });
      tab = result.active_tab;
    } catch (e) {
      error = e instanceof ApiError ? e.messages.join('; ') : String(e);
    } finally {
      busy = false;
    }
  }
</script>

<section class="card">
  <h2>Search test</h2>
  {#if !pipeline}
    <p class="lead">Create the pipeline first, then try searches here.</p>
  {:else}
    {#if dirty}<p class="note">Searching the saved version — save to test your latest changes.</p>{/if}
    <form class="bar" on:submit|preventDefault={() => run(null)}>
      <label class="sr-only" for="pipeline-q">Test query</label>
      <input id="pipeline-q" bind:value={q} placeholder="Try “wireless charger”" />
      <button class="btn-primary" disabled={busy}>{busy ? 'Searching…' : 'Search all tabs'}</button>
    </form>

    {#if error}<p class="error" role="alert">{error}</p>{/if}

    {#if result}
      <div class="tabs" role="tablist" aria-label="Result tabs">
        {#each result.tabs as t (t.key)}
          <button role="tab" aria-selected={t.key === result.active_tab} class:active={t.key === result.active_tab}
                  on:click={() => run(t.key)} disabled={busy}>
            {t.label} <span class="count">{t.error ? '!' : t.found.toLocaleString()}</span>
          </button>
        {/each}
      </div>
      {#each result.tabs.filter(t => t.error) as t}
        <p class="error">{t.label}: {t.error === 'timeout' ? 'timed out' : `failed (${t.error})`} — the other tabs still answered.</p>
      {/each}
      {#if result.hits.length === 0}
        <p class="lead">No results.</p>
      {:else}
        <ul class="grid">
          {#each result.hits as h, i (i)}
            <li class="hit">
              <div class="thumb">
                {#if cardText(h._card.image)}<img src={cardText(h._card.image)} alt="" loading="lazy" />{/if}
              </div>
              <span class="src">{labels.get(h._source) ?? h._source}</span>
              <div class="t">{cardText(h._card.title) || '(no title)'}</div>
              {#if cardText(h._card.price)}<div class="price">{cardText(h._card.price)}</div>{/if}
            </li>
          {/each}
        </ul>
      {/if}
    {/if}
  {/if}
</section>

<style>
  .card { background: var(--bg-2); border: 1px solid var(--border); border-radius: 12px; padding: 20px; display: flex; flex-direction: column; gap: 14px; }
  h2 { margin: 0; font-size: 15px; color: var(--text); }
  .lead { margin: 0; font-size: 13px; color: var(--text-4); }
  .note { margin: 0; font-size: 12px; color: var(--text-4); background: var(--bg-3); padding: 8px 12px; border-radius: 8px; }
  .bar { display: flex; gap: 10px; flex-wrap: wrap; }
  .bar input { flex: 1; min-width: 220px; min-height: 38px; padding: 0 12px; border: 1px solid var(--border-2); border-radius: 8px; background: var(--input-bg); color: var(--text); font-size: 14px; }
  .btn-primary { min-height: 38px; padding: 0 16px; border-radius: 8px; border: none; background: var(--accent); color: #fff; font-weight: 600; font-size: 13px; cursor: pointer; }
  .error { margin: 0; font-size: 12px; color: var(--danger-text); }
  .tabs { display: flex; border-bottom: 1px solid var(--border); overflow-x: auto; }
  .tabs button { background: none; border: none; border-bottom: 2px solid transparent; margin-bottom: -1px; padding: 8px 14px; color: var(--text-4); font-size: 13px; cursor: pointer; white-space: nowrap; }
  .tabs button.active { color: var(--accent); border-bottom-color: var(--accent); font-weight: 600; }
  .count { font-size: 11px; color: var(--text-5); margin-left: 4px; }
  .grid { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 12px; }
  .hit { border: 1px solid var(--border); border-radius: 10px; padding: 10px; display: flex; flex-direction: column; gap: 6px; }
  .thumb { aspect-ratio: 1; background: var(--bg-3); border-radius: 6px; overflow: hidden; }
  .thumb img { width: 100%; height: 100%; object-fit: contain; }
  .src { align-self: flex-start; font-size: 10px; text-transform: uppercase; letter-spacing: 0.5px; color: var(--text-5); }
  .t { font-size: 13px; font-weight: 600; color: var(--text); }
  .price { font-size: 13px; color: var(--accent); font-weight: 600; }
  button:disabled { opacity: 0.6; cursor: default; }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
