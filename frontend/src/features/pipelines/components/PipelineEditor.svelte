<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->

<script lang="ts">
  /**
   * Pipeline editor: header with Save / Delete, a tab per area (Sources, one
   * per source, Search test, API). Emits ``saved`` (id) and ``deleted``.
   */
  import { createEventDispatcher } from 'svelte';
  import type { IndexMeta } from '../../../lib/types';
  import { pipelinesStore } from '../pipelines-store';
  import { isDirty } from '../draft';
  import SourcesTab from './SourcesTab.svelte';
  import SourceTab from './SourceTab.svelte';
  import SearchTestTab from './SearchTestTab.svelte';
  import ApiTab from './ApiTab.svelte';

  export let indexes: IndexMeta[] = [];

  const dispatch = createEventDispatcher<{ saved: string; deleted: void }>();

  $: st = $pipelinesStore;
  $: draft = st.draft;
  $: dirty = draft ? isDirty(draft, st.saved) : false;
  $: indexById = new Map(indexes.map(i => [i.id, i]));
  let tabs: Array<{ key: string; label: string; muted?: boolean }> = [];
  $: tabs = draft ? [
    { key: 'sources', label: 'Sources' },
    ...draft.sources.map(s => ({ key: s.index_id, label: s.label || s.index_id, muted: !s.enabled })),
    { key: 'search', label: 'Search test' },
    { key: 'api', label: 'API' },
  ] : [];
  $: activeSource = draft?.sources.find(s => s.index_id === st.tab) ?? null;
  // A source tab whose source was just removed falls back to Sources.
  $: if (draft && !tabs.some(t => t.key === st.tab)) pipelinesStore.setTab('sources');

  let confirmingDelete = false;

  /** Browser reload / close with unsaved edits asks first. */
  function beforeUnload(e: BeforeUnloadEvent) {
    if (!dirty) return;
    e.preventDefault();
    e.returnValue = '';
  }

  async function save() {
    const saved = await pipelinesStore.save();
    if (saved) dispatch('saved', saved.id);
  }

  async function remove() {
    confirmingDelete = false;
    if (await pipelinesStore.remove()) dispatch('deleted');
  }
</script>

<svelte:window on:beforeunload={beforeUnload} />

{#if st.loading}
  <div class="state"><div class="spinner" aria-label="Loading pipeline"></div></div>
{:else if !draft}
  <div class="state">
    {#each st.errors as e}<p class="error-text">{e}</p>{/each}
  </div>
{:else}
  <div class="editor">
    <header class="head">
      <div class="title">
        <div class="crumb">Pipelines / {st.saved ? st.saved.name : 'New'}</div>
        <h1>{draft.name || 'New pipeline'}</h1>
        {#if draft.slug}
          <p class="sub">One search API over {draft.sources.length} source{draft.sources.length === 1 ? '' : 's'} · slug <code>{draft.slug}</code></p>
        {/if}
      </div>
      <div class="actions">
        {#if dirty}<span class="unsaved" role="status">Unsaved changes</span>{/if}
        <button class="btn-danger" on:click={() => confirmingDelete = true} disabled={st.saving}>
          {st.saved ? 'Delete' : 'Discard'}
        </button>
        <button class="btn-primary" on:click={save} disabled={st.saving || (!dirty && !!st.saved)}>
          {st.saving ? 'Saving…' : st.saved ? 'Save pipeline' : 'Create pipeline'}
        </button>
      </div>
    </header>

    {#if st.errors.length}
      <div class="errors" role="alert">
        <strong>Can't save yet:</strong>
        <ul>{#each st.errors as e}<li>{e}</li>{/each}</ul>
      </div>
    {/if}

    <div class="tabs" role="tablist" aria-label="Pipeline configuration">
      {#each tabs as t (t.key)}
        <button role="tab" aria-selected={st.tab === t.key} class:active={st.tab === t.key} class:muted={t.muted}
                on:click={() => pipelinesStore.setTab(t.key)}>
          {t.label}
        </button>
      {/each}
    </div>

    <div class="body" role="tabpanel">
      {#if st.tab === 'sources'}
        <SourcesTab {draft} {indexes} />
      {:else if st.tab === 'search'}
        <SearchTestTab pipeline={st.saved} {dirty} />
      {:else if st.tab === 'api'}
        <ApiTab pipeline={st.saved} />
      {:else if activeSource}
        <SourceTab source={activeSource} index={indexById.get(activeSource.index_id) ?? null} />
      {/if}
    </div>
  </div>

  {#if confirmingDelete}
    <!-- svelte-ignore a11y-click-events-have-key-events a11y-no-noninteractive-element-interactions -->
    <div class="overlay" role="dialog" aria-modal="true" aria-labelledby="del-title" on:click|self={() => confirmingDelete = false}>
      <div class="modal">
        <h3 id="del-title">{st.saved ? 'Delete pipeline' : 'Discard new pipeline'}</h3>
        <p>
          {#if st.saved}
            Delete <strong>{st.saved.name}</strong>? Storefronts using <code>{st.saved.slug}</code> will stop getting results.
            The sources themselves are not changed.
          {:else}
            Discard this pipeline? Nothing has been saved yet.
          {/if}
        </p>
        <div class="modal-actions">
          <button class="btn-secondary" on:click={() => confirmingDelete = false}>Cancel</button>
          <button class="btn-danger solid" on:click={remove}>{st.saved ? 'Yes, delete' : 'Discard'}</button>
        </div>
      </div>
    </div>
  {/if}
{/if}

<style>
  .editor { padding: 28px 32px; display: flex; flex-direction: column; gap: 18px; max-width: 1200px; }
  .state { padding: 48px; display: flex; flex-direction: column; align-items: center; gap: 8px; }
  .head { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 16px; }
  .title { flex: 1; min-width: 240px; }
  .crumb { font-size: 12px; color: var(--text-5); }
  h1 { margin: 4px 0 0; font-size: 22px; color: var(--text); }
  .sub { margin: 6px 0 0; font-size: 13px; color: var(--text-4); }
  code { background: var(--bg-3); padding: 1px 6px; border-radius: 4px; font-size: 12px; }
  .actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .unsaved { font-size: 12px; color: var(--text-4); }
  .errors {
    background: var(--danger-bg); border: 1px solid var(--danger-border); color: var(--danger-text);
    border-radius: 8px; padding: 12px 16px; font-size: 13px;
  }
  .errors ul { margin: 6px 0 0; padding-left: 18px; }
  .error-text { color: var(--danger-text); font-size: 13px; margin: 0; }
  .tabs { display: flex; border-bottom: 1px solid var(--border); overflow-x: auto; scrollbar-width: none; }
  .tabs button {
    background: none; border: none; border-bottom: 2px solid transparent; margin-bottom: -1px;
    padding: 10px 16px; color: var(--text-4); font-size: 13px; cursor: pointer; white-space: nowrap;
  }
  .tabs button.active { color: var(--accent); border-bottom-color: var(--accent); font-weight: 600; }
  .tabs button:hover:not(.active) { color: var(--text-3); }
  .tabs button.muted:not(.active) { opacity: 0.6; }
  .btn-primary, .btn-secondary, .btn-danger {
    min-height: 36px; padding: 0 16px; border-radius: 8px; font-size: 13px; font-weight: 600; cursor: pointer;
  }
  .btn-primary { background: var(--accent); color: #fff; border: none; }
  .btn-primary:hover:not(:disabled) { background: var(--accent-hover); }
  .btn-secondary { background: none; color: var(--text-3); border: 1px solid var(--border-2); }
  .btn-danger { background: none; color: var(--danger-text); border: 1px solid var(--danger-border); }
  .btn-danger.solid { background: var(--danger-bg); }
  button:disabled { opacity: 0.5; cursor: default; }
  .overlay { position: fixed; inset: 0; background: rgba(0, 0, 0, 0.5); display: flex; align-items: center; justify-content: center; z-index: 50; }
  .modal { background: var(--bg-2); border: 1px solid var(--border-2); border-radius: 12px; padding: 24px; max-width: 420px; width: calc(100% - 32px); }
  .modal h3 { margin: 0 0 8px; font-size: 16px; color: var(--text); }
  .modal p { margin: 0 0 18px; font-size: 13px; color: var(--text-3); line-height: 1.5; }
  .modal-actions { display: flex; justify-content: flex-end; gap: 10px; }
  .spinner { width: 24px; height: 24px; border: 2px solid var(--border-2); border-top-color: var(--accent); border-radius: 50%; animation: spin 0.8s linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
  @media (max-width: 767px) { .editor { padding: 16px; } }
</style>
