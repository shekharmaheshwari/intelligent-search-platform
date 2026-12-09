<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->

<script lang="ts">
  /**
   * One source's settings inside the pipeline: tab label, fixed filter and
   * card field mapping, with a live card preview from a sample document.
   */
  import type { IndexMeta } from '../../../lib/types';
  import { pipelinesStore } from '../pipelines-store';
  import { pipelineRepository } from '../PipelineRepository';
  import { setCardField, updateSource, type SourceDraft } from '../draft';
  import { parseFixedFilter } from '../fixedFilter';
  import { cardFor, cardText, fieldPaths } from '../cardMapping';
  import { CARD_ROLES, type CardRole } from '../types';

  export let source: SourceDraft;
  export let index: IndexMeta | null;

  const ROLE_LABELS: Record<CardRole, string> = {
    title: 'Title', price: 'Price', image: 'Image', badge: 'Badge', url: 'Link', subtitle: 'Subtitle',
  };

  const edit = pipelinesStore.edit.bind(pipelinesStore);
  const val = (e: Event) => (e.currentTarget as HTMLInputElement).value;

  let sample: Record<string, unknown> | null = null;
  let filterable: string[] = [];
  let loadedFor = '';
  let sampleError = '';

  $: if (source.index_id !== loadedFor) load(source.index_id);

  async function load(indexId: string) {
    loadedFor = indexId;
    sample = null;
    filterable = [];
    sampleError = '';
    const [doc, fields] = await Promise.allSettled([
      pipelineRepository.sampleDocument(indexId),
      pipelineRepository.filterableFields(indexId),
    ]);
    if (loadedFor !== indexId) return;   // switched tabs meanwhile
    if (doc.status === 'fulfilled') sample = doc.value;
    else sampleError = 'Could not load a sample document';
    if (fields.status === 'fulfilled') filterable = fields.value;
  }

  $: filterCheck = parseFixedFilter(source.fixedFilterText);
  $: unknownFilterFields = filterCheck.error ? [] : Object.keys(filterCheck.value).filter(f => !filterable.includes(f));
  $: paths = sample ? fieldPaths(sample) : [];
  $: card = sample ? cardFor(sample, source.card_mapping) : null;
  $: listId = `paths-${source.index_id}`;
</script>

<div class="layout">
  <section class="card main">
    <div>
      <h2>{source.label || source.index_id} tab</h2>
      <p class="lead">How the <strong>{index?.name ?? source.index_id}</strong> source appears in this pipeline.</p>
    </div>

    <div class="grid">
      <label>Tab label
        <input value={source.label} maxlength="40" on:input={e => edit(d => updateSource(d, source.index_id, { label: val(e) }))} />
      </label>
      <label>Fixed filter <span class="hint">(optional, always applied)</span>
        <input value={source.fixedFilterText} placeholder="in_stock:=true && brand:=[Aurora, Nova]"
               aria-invalid={!!filterCheck.error} aria-describedby="filter-help"
               on:input={e => edit(d => updateSource(d, source.index_id, { fixedFilterText: val(e) }))} />
        <span id="filter-help" class="help" class:bad={filterCheck.error || unknownFilterFields.length}>
          {#if filterCheck.error}
            {filterCheck.error}
          {:else if unknownFilterFields.length}
            This source cannot filter on {unknownFilterFields.join(', ')}.
          {:else if filterable.length}
            Filterable: {filterable.join(', ')}
          {:else}
            This source has no filterable fields.
          {/if}
        </span>
      </label>
    </div>

    <div>
      <h3>Card field mapping</h3>
      <p class="lead">Sources name fields differently. Map them so every tab shows the same product card. Leave a role empty to use the field with the same name.</p>
      <datalist id={listId}>{#each paths as p}<option value={p}></option>{/each}</datalist>
      <div class="mapping">
        {#each CARD_ROLES as role}
          <label class="map-row">
            <span class="role">{ROLE_LABELS[role]}</span>
            <span class="arrow" aria-hidden="true">→</span>
            <input list={listId} value={source.card_mapping[role] ?? ''} placeholder={role}
                   on:input={e => edit(d => setCardField(d, source.index_id, role, val(e)))} />
            <span class="value" title={card ? cardText(card[role]) : ''}>{card ? cardText(card[role]) || '—' : ''}</span>
          </label>
        {/each}
      </div>
    </div>
  </section>

  <aside class="side">
    <div class="card">
      <div class="kicker">Source summary</div>
      <div class="kv"><span>Documents</span><strong>{index ? index.doc_count.toLocaleString() : '—'}</strong></div>
      <div class="kv"><span>Type</span><strong>{index?.is_external ? 'External' : 'ISP-managed'}</strong></div>
      <div class="kv"><span>Filterable fields</span><strong>{filterable.length}</strong></div>
      <div class="kv"><span>Status in pipeline</span><strong>{source.enabled ? 'Enabled' : 'Disabled'}</strong></div>
    </div>
    <div class="card">
      <div class="kicker">Card preview</div>
      {#if card}
        <div class="thumb">
          {#if cardText(card.image)}<img src={cardText(card.image)} alt="" />{:else}<span aria-hidden="true">▢</span>{/if}
        </div>
        {#if cardText(card.badge)}<div class="badge">{cardText(card.badge)}</div>{/if}
        <div class="p-title">{cardText(card.title) || 'No title — map the Title role'}</div>
        {#if cardText(card.subtitle)}<div class="p-sub">{cardText(card.subtitle)}</div>{/if}
        {#if cardText(card.price)}<div class="p-price">{cardText(card.price)}</div>{/if}
      {:else if sampleError}
        <p class="lead">{sampleError}</p>
      {:else}
        <p class="lead">Loading a sample document…</p>
      {/if}
    </div>
  </aside>
</div>

<style>
  .layout { display: flex; flex-wrap: wrap; gap: 16px; align-items: flex-start; }
  .main { flex: 2 1 460px; min-width: 0; }
  .side { flex: 1 1 240px; min-width: 0; display: flex; flex-direction: column; gap: 16px; }
  .card { background: var(--bg-2); border: 1px solid var(--border); border-radius: 12px; padding: 20px; display: flex; flex-direction: column; gap: 14px; }
  .side .card { gap: 8px; }
  h2 { margin: 0; font-size: 15px; color: var(--text); }
  h3 { margin: 0 0 4px; font-size: 14px; color: var(--text); }
  .lead { margin: 4px 0 0; font-size: 12px; color: var(--text-4); }
  .hint { font-weight: 400; color: var(--text-5); }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 14px; }
  label { display: flex; flex-direction: column; gap: 6px; font-size: 12px; font-weight: 500; color: var(--text-3); }
  input { min-height: 36px; padding: 0 10px; border: 1px solid var(--border-2); border-radius: 8px; background: var(--input-bg); color: var(--text); font-size: 13px; }
  input[aria-invalid='true'] { border-color: var(--danger-border); }
  .help { font-weight: 400; font-size: 11px; color: var(--text-5); }
  .help.bad { color: var(--danger-text); }
  .mapping { display: flex; flex-direction: column; gap: 8px; margin-top: 12px; }
  .map-row { flex-direction: row; align-items: center; gap: 10px; }
  .role { width: 70px; font-size: 13px; color: var(--text-2); }
  .arrow { color: var(--text-6); }
  .map-row input { flex: 1; font-family: ui-monospace, Menlo, monospace; font-size: 12px; min-width: 0; }
  .value { width: 160px; font-size: 12px; color: var(--text-4); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 400; }
  .kicker { font-size: 11px; font-weight: 700; color: var(--text-5); text-transform: uppercase; letter-spacing: 0.6px; }
  .kv { display: flex; justify-content: space-between; font-size: 13px; color: var(--text-4); }
  .kv strong { color: var(--text); }
  .thumb { aspect-ratio: 4 / 3; border-radius: 8px; background: var(--bg-3); display: flex; align-items: center; justify-content: center; overflow: hidden; color: var(--text-6); font-size: 28px; }
  .thumb img { width: 100%; height: 100%; object-fit: contain; }
  .badge { align-self: flex-start; font-size: 11px; background: var(--accent-dim); color: var(--accent); padding: 2px 8px; border-radius: 6px; }
  .p-title { font-weight: 600; font-size: 14px; color: var(--text); }
  .p-sub { font-size: 12px; color: var(--text-4); }
  .p-price { font-size: 14px; font-weight: 600; color: var(--accent); }
  @media (max-width: 767px) { .value { display: none; } }
</style>
