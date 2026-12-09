<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->

<script lang="ts">
  /** Name and slug, the sources in tab order, and tab/merge settings. */
  import type { IndexMeta } from '../../../lib/types';
  import { pipelinesStore } from '../pipelines-store';
  import {
    addSource, defaultTabOptions, moveSource, removeSource, setField, setName, setSettings, updateSource,
    type PipelineDraft,
  } from '../draft';

  export let draft: PipelineDraft;
  export let indexes: IndexMeta[] = [];

  const edit = pipelinesStore.edit.bind(pipelinesStore);

  $: indexById = new Map(indexes.map(i => [i.id, i]));
  $: available = indexes.filter(i => !draft.sources.some(s => s.index_id === i.id));
  $: tabOptions = defaultTabOptions(draft);
  let picked = '';

  function add() {
    const idx = indexById.get(picked);
    if (idx) edit(d => addSource(d, { id: idx.id, name: idx.name }));
    picked = '';
  }

  const val = (e: Event) => (e.currentTarget as HTMLInputElement).value;
  const num = (e: Event) => Number((e.currentTarget as HTMLInputElement).value);
  const checked = (e: Event) => (e.currentTarget as HTMLInputElement).checked;
</script>

<div class="stack">
  <section class="card">
    <h2>Details</h2>
    <div class="grid">
      <label>Name
        <input value={draft.name} maxlength="80" on:input={e => edit(d => setName(d, val(e)))} placeholder="Mobile Store" />
      </label>
      <label>Slug <span class="hint">used in the API URL</span>
        <input value={draft.slug} maxlength="63" on:input={e => edit(d => setField(d, 'slug', val(e)))} placeholder="mobile-store" />
      </label>
      <label class="wide">Description <span class="hint">(optional)</span>
        <input value={draft.description} on:input={e => edit(d => setField(d, 'description', val(e)))} />
      </label>
    </div>
  </section>

  <section class="card">
    <div class="row-head">
      <div>
        <h2>Sources in this pipeline</h2>
        <p class="lead">Each source becomes a tab and keeps its own ranking, boosts and personalisation.</p>
      </div>
      <div class="add">
        <label class="sr-only" for="add-source">Source to add</label>
        <select id="add-source" bind:value={picked} disabled={!available.length}>
          <option value="">{available.length ? 'Choose a source…' : 'All sources added'}</option>
          {#each available as i (i.id)}<option value={i.id}>{i.name}</option>{/each}
        </select>
        <button class="btn-secondary" on:click={add} disabled={!picked}>+ Add source</button>
      </div>
    </div>

    {#if draft.sources.length === 0}
      <p class="empty">No sources yet. Add the indexes this pipeline should search.</p>
    {:else}
      <ol class="sources">
        {#each draft.sources as s, i (s.index_id)}
          {@const idx = indexById.get(s.index_id)}
          <li class="source" class:off={!s.enabled}>
            <div class="order">
              <button aria-label="Move {s.label} earlier" disabled={i === 0}
                      on:click={() => edit(d => moveSource(d, s.index_id, -1))}>↑</button>
              <span>#{i + 1}</span>
              <button aria-label="Move {s.label} later" disabled={i === draft.sources.length - 1}
                      on:click={() => edit(d => moveSource(d, s.index_id, 1))}>↓</button>
            </div>
            <div class="info">
              <div class="label">{s.label || '(no label)'}</div>
              <div class="meta">
                {#if idx}Source: {idx.name} · {idx.doc_count.toLocaleString()} documents{:else}<span class="warn">Index {s.index_id} no longer exists</span>{/if}
              </div>
            </div>
            <div class="chip">{s.fixedFilterText ? `Filter: ${s.fixedFilterText}` : 'No filter'}</div>
            <button class="toggle" class:on={s.enabled} aria-pressed={s.enabled}
                    on:click={() => edit(d => updateSource(d, s.index_id, { enabled: !s.enabled }))}>
              {s.enabled ? 'Enabled' : 'Disabled'}
            </button>
            <button class="btn-secondary" on:click={() => pipelinesStore.setTab(s.index_id)}>Configure</button>
            <button class="remove" aria-label="Remove {s.label}" title="Remove from pipeline"
                    on:click={() => edit(d => removeSource(d, s.index_id))}>✕</button>
          </li>
        {/each}
      </ol>
    {/if}
  </section>

  <section class="card">
    <h2>Tabs and merging</h2>
    <div class="grid">
      <label class="check">
        <input type="checkbox" checked={draft.settings.show_all_tab}
               on:change={e => edit(d => setSettings(d, { show_all_tab: checked(e) }))} />
        Show an “All” tab with every source merged by rank
      </label>
      <label>Default tab
        <select value={draft.settings.default_tab} disabled={!tabOptions.length}
                on:change={e => edit(d => setSettings(d, { default_tab: val(e) }))}>
          {#each tabOptions as o (o.key)}<option value={o.key}>{o.label}</option>{/each}
        </select>
      </label>
      <label>All-tab ranking
        <select value={draft.settings.merge_strategy} on:change={e => edit(d => setSettings(d, { merge_strategy: val(e) }))}>
          <option value="rrf">Best match first (reciprocal rank fusion)</option>
          <option value="interleave">Take turns between sources</option>
        </select>
      </label>
    </div>
    <details>
      <summary>Limits</summary>
      <div class="grid">
        <label>Source timeout (seconds)
          <input type="number" min="0.1" max="10" step="0.1" value={draft.settings.source_timeout_s}
                 on:change={e => edit(d => setSettings(d, { source_timeout_s: num(e) }))} />
        </label>
        <label>Sources searched at once
          <input type="number" min="1" max="32" value={draft.settings.max_concurrency}
                 on:change={e => edit(d => setSettings(d, { max_concurrency: num(e) }))} />
        </label>
        <label>Deepest All-tab page
          <input type="number" min="1" max="50" value={draft.settings.max_all_page}
                 on:change={e => edit(d => setSettings(d, { max_all_page: num(e) }))} />
        </label>
      </div>
      <p class="lead">A source that is slower than the timeout shows an error on its tab; the other tabs still answer.</p>
    </details>
  </section>
</div>

<style>
  .stack { display: flex; flex-direction: column; gap: 16px; }
  .card { background: var(--bg-2); border: 1px solid var(--border); border-radius: 12px; padding: 20px; display: flex; flex-direction: column; gap: 14px; }
  h2 { margin: 0; font-size: 15px; color: var(--text); }
  .lead { margin: 4px 0 0; font-size: 12px; color: var(--text-4); }
  .hint { font-weight: 400; color: var(--text-5); }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 14px; }
  .wide { grid-column: 1 / -1; }
  label { display: flex; flex-direction: column; gap: 6px; font-size: 12px; font-weight: 500; color: var(--text-3); }
  label.check { flex-direction: row; align-items: center; gap: 8px; grid-column: 1 / -1; font-size: 13px; }
  input:not([type='checkbox']), select {
    min-height: 36px; padding: 0 10px; border: 1px solid var(--border-2); border-radius: 8px;
    background: var(--input-bg); color: var(--text); font-size: 13px;
  }
  input[type='checkbox'] { width: 16px; height: 16px; accent-color: var(--accent); }
  .row-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 12px; align-items: flex-end; }
  .add { display: flex; gap: 8px; flex-wrap: wrap; }
  .empty { margin: 0; font-size: 13px; color: var(--text-5); }
  .sources { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
  .source { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; padding: 12px 14px; border: 1px solid var(--border); border-radius: 10px; }
  .source.off { opacity: 0.7; }
  .order { display: flex; align-items: center; gap: 4px; font-size: 12px; color: var(--text-5); }
  .order button { background: none; border: 1px solid var(--border-2); border-radius: 6px; color: var(--text-4); width: 26px; height: 26px; cursor: pointer; }
  .info { flex: 1; min-width: 160px; }
  .label { font-weight: 600; font-size: 14px; color: var(--text); }
  .meta { font-size: 12px; color: var(--text-5); }
  .warn { color: var(--danger-text); }
  .chip { font-size: 12px; color: var(--text-3); background: var(--bg-3); padding: 4px 10px; border-radius: 6px; max-width: 280px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .toggle { min-width: 88px; min-height: 32px; border-radius: 8px; font-size: 12px; font-weight: 600; cursor: pointer; border: 1px solid var(--border-2); background: var(--bg-3); color: var(--text-4); }
  .toggle.on { border-color: var(--accent-border); background: var(--accent-dim); color: var(--accent); }
  .remove { background: none; border: none; color: var(--text-6); cursor: pointer; font-size: 13px; padding: 6px; }
  .remove:hover { color: var(--danger-text); }
  .btn-secondary { min-height: 32px; padding: 0 12px; border-radius: 8px; font-size: 12px; font-weight: 600; cursor: pointer; background: none; color: var(--text-3); border: 1px solid var(--border-2); }
  button:disabled { opacity: 0.45; cursor: default; }
  details summary { cursor: pointer; font-size: 13px; color: var(--text-3); margin-bottom: 12px; }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
