<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import Canvas          from './Canvas.svelte';
  import PropertiesPanel from './PropertiesPanel.svelte';
  import PreviewPane     from './PreviewPane.svelte';
  import SampleNotice    from './SampleNotice.svelte';
  import { editingTemplate, openTemplate, saveTemplate, templateSaveState } from '../../lib/controller/templateEditController.js';
  import { getTemplate } from '../../lib/repository/templatesRepository.js';
  import { isNewPageStart, startNewPage } from '../../lib/controller/startPageController.js';
  import { config, selectedId, savedPageId, saving, saveError, ispIndexes, ispPipelines, builderView } from '../../lib/stores/builderStore.js';
  import {
    loadIndexes, loadPipelines, loadSourceFields, onSourceChange as ctrlSourceChange,
    loadAllPages, publish as ctrlPublish, removePage as ctrlRemovePage,
  } from '../../lib/controller/pageController.js';
  import { activeView, hasBlocks, openInBestView } from '../../lib/controller/builderViewController.js';
  import { sites } from '../../lib/controller/pageSiteController.js';
  import { pageUrl } from '../../lib/sites/pageUrl.js';
  import { choiceValue, parseChoice } from '../../lib/search/sourceChoice.js';
  import { fetchPage } from '../../lib/repository/pagesRepository.js';
  import type { PageRecord } from '../../lib/types.js';
  import { withDefaults } from '../../lib/types.js';
  import { themeFontsHref } from '../../lib/helpers/themeHelper.js';
  import { authRequired, ISP_UI_URL } from '../../lib/auth.js';

  $: fontUrl = themeFontsHref($config.theme);

  let pages:      PageRecord[] = [];
  let showPages   = false;
  let copiedUrl   = false;
  let published: PageRecord | null = null;
  $: publishedUrl = published ? pageUrl(published, $sites) : '';

  onMount(async () => {
    // A 401 here flips `authRequired`, which shows the sign-in notice below.
    const [, list] = await Promise.all([
      loadIndexes().catch(() => undefined),
      loadAllPages().catch(() => [] as PageRecord[]),
      loadPipelines(),
    ]);
    pages = list ?? [];

    const params  = new URLSearchParams(window.location.search);
    const preload = params.get('page');
    const template = params.get('template');   // editing a saved template
    const index   = params.get('index');       // opened from an index in ISP
    const pipeline = params.get('pipeline');   // …or from a pipeline
    if (template) {
      const rec = await getTemplate(template).catch(() => null);
      if (rec) openTemplate(rec);
      else saveError.set('That template no longer exists.');
    } else if (preload) {
      const record = pages.find(p => p.id === preload) ?? await fetchPage(preload).catch(() => null);
      if (record) loadPage(record);
    } else if (isNewPageStart(params)) {
      await startNewPage(params);              // "New page" with a template (and a site)
    } else if (pipeline && $ispPipelines.some(p => p.id === pipeline)) {
      await ctrlSourceChange({ kind: 'pipeline', id: pipeline });
    } else if (index && $ispIndexes.some(i => i.id === index)) {
      await ctrlSourceChange({ kind: 'index', id: index });
    }
  });

  async function onSourceChange(e: Event) {
    await ctrlSourceChange(parseChoice((e.target as HTMLSelectElement).value));
  }

  async function publish() {
    try {
      const record = await ctrlPublish();
      if (!$savedPageId) pages = [record, ...pages];
      published = record;
    } catch { /* saveError already set by controller */ }
  }

  function copyUrl() {
    navigator.clipboard.writeText(publishedUrl);
    copiedUrl = true;
    setTimeout(() => copiedUrl = false, 2000);
  }

  function loadPage(p: PageRecord) {
    editingTemplate.set(null);
    config.set(withDefaults(p.config));
    savedPageId.set(p.id);
    // Field list for the card dropdowns and the facet checklist (keeps the page's saved facets).
    loadSourceFields($config);
    published = p;
    openInBestView($config);
    showPages = false;
  }

  async function removePage(e: MouseEvent, p: PageRecord) {
    e.stopPropagation();
    if (!confirm(`Delete "${p.config.page_title}"?`)) return;
    await ctrlRemovePage(p.id);
    pages = pages.filter(x => x.id !== p.id);
    if (published?.id === p.id) published = null;
  }
</script>

<svelte:head>
  {#if fontUrl}<link rel="stylesheet" href={fontUrl} />{/if}
</svelte:head>

<div class="builder">

  {#if $authRequired}
    <div class="auth-bar" role="alert">
      <strong>Sign in through ISP to use the Site Builder.</strong>
      Your ISP session is missing or has expired. Open ISP, then click <em>Site Builder</em> in the sidebar.
      <a href={ISP_UI_URL} target="_blank" rel="noopener">Open ISP ↗</a>
    </div>
  {/if}

  <!-- ── Top bar ─────────────────────────────────────────────────── -->
  <header class="topbar">
    <div class="topbar-left">
      <a class="logo" href="/console">✦ Site Builder</a>
      <select class="index-select" aria-label="What this page searches"
              value={choiceValue($config)} on:change={onSourceChange}>
        <option value="">Select an index or pipeline…</option>
        <optgroup label="Indexes">
          {#each $ispIndexes as idx}
            <option value="index:{idx.id}">{idx.name}</option>
          {/each}
        </optgroup>
        {#if $ispPipelines.length}
          <optgroup label="Pipelines (a tab per source)">
            {#each $ispPipelines as p}
              <option value="pipeline:{p.id}">{p.name}</option>
            {/each}
          </optgroup>
        {/if}
      </select>
    </div>

    <div class="topbar-right">
      <button class="btn-pages" on:click={() => showPages = !showPages}>
        My Pages {showPages ? '▲' : '▼'}
      </button>
      {#if $hasBlocks && !$editingTemplate}
        <button class="btn-pages" aria-pressed={$builderView === 'preview'}
                on:click={() => builderView.update(v => (v === 'preview' ? 'canvas' : 'preview'))}>
          {$builderView === 'preview' ? 'Edit blocks' : 'Preview'}
        </button>
      {/if}
      <button class="btn-settings" on:click={() => selectedId.set(null)} title="Page settings">
        ⚙
      </button>
      {#if $editingTemplate}
        {#if $templateSaveState.saved}<span class="saved-note" role="status">Saved</span>{/if}
        <button class="btn-publish" on:click={saveTemplate} disabled={$templateSaveState.saving}>
          {$templateSaveState.saving ? 'Saving…' : 'Save template'}
        </button>
      {:else}
      <button class="btn-publish" on:click={publish} disabled={!(choiceValue($config) || $config.kind === 'content') || $saving}>
        {$saving ? 'Saving…' : $savedPageId ? 'Update' : 'Publish'}
      </button>
      {/if}
    </div>
  </header>

  <!-- ── My Pages dropdown ──────────────────────────────────────── -->
  {#if showPages}
    <div class="pages-dropdown">
      {#if pages.length === 0}
        <p class="no-pages">No pages yet.</p>
      {:else}
        {#each pages as p}
          <div class="page-row">
            <button class="page-row-main" on:click={() => loadPage(p)}>
              <span class="page-name">{p.config.page_title}</span>
              <span class="page-url">{pageUrl(p, $sites)}</span>
            </button>
            <button class="page-delete" title="Delete page" on:click={(e) => removePage(e, p)}>🗑</button>
          </div>
        {/each}
      {/if}
    </div>
  {/if}

  <!-- ── Published URL bar ─────────────────────────────────────── -->
  {#if publishedUrl && !$editingTemplate}
    <div class="url-bar">
      <span class="url-label">Live at</span>
      <a class="url-link" href={publishedUrl} target="_blank">{publishedUrl}</a>
      <button class="url-copy" on:click={copyUrl}>
        {copiedUrl ? '✓ Copied' : 'Copy'}
      </button>
    </div>
  {/if}

  {#if $saveError}
    <div class="error-bar">{$saveError}</div>
  {/if}

  {#if !$editingTemplate}<SampleNotice />{/if}

  <!-- ── Main layout ────────────────────────────────────────────── -->
  <div class="builder-body">
    {#if $activeView === 'preview'}<PreviewPane />{:else}<Canvas />{/if}
    <PropertiesPanel />
  </div>

</div>

<style>
  .auth-bar     { padding: 10px 20px; background: #fffbeb; border-bottom: 1px solid #fcd34d; color: #92400e; font-size: 13px; }
  .auth-bar a   { margin-left: 8px; color: #b45309; font-weight: 600; }
  .builder      { display: flex; flex-direction: column; height: 100vh; font-family: system-ui, sans-serif; }

  /* topbar */
  .topbar       { display: flex; align-items: center; justify-content: space-between;
                  padding: 10px 20px; background: #fff; border-bottom: 1px solid #e5e7eb;
                  flex-shrink: 0; gap: 16px; }
  .topbar-left  { display: flex; align-items: center; gap: 16px; }
  .topbar-right { display: flex; align-items: center; gap: 8px; }
  .logo         { font-size: 15px; font-weight: 700; color: #6366f1; white-space: nowrap; text-decoration:none; }

  .index-select { padding: 7px 12px; border: 1px solid #d1d5db; border-radius: 6px;
                  font-size: 13px; font-family: inherit; outline: none; max-width: 260px; }
  .index-select:focus { border-color: #6366f1; }

  .btn-pages    { padding: 7px 12px; border: 1px solid #d1d5db; border-radius: 6px;
                  background: #fff; font-size: 12px; cursor: pointer; }
  .btn-settings { padding: 7px 10px; border: 1px solid #d1d5db; border-radius: 6px;
                  background: #fff; font-size: 14px; cursor: pointer; }
  .saved-note   { align-self: center; color: #059669; font-size: 13px; }
  .btn-publish  { padding: 8px 18px; background: #6366f1; color: #fff; border: none;
                  border-radius: 6px; font-size: 13px; font-weight: 600; cursor: pointer; }
  .btn-publish:disabled { opacity: 0.4; cursor: not-allowed; }

  /* pages dropdown */
  .pages-dropdown { background: #fff; border-bottom: 1px solid #e5e7eb;
                    padding: 8px 20px; display: flex; flex-direction: column; gap: 4px; }
  .no-pages       { font-size: 12px; color: #9ca3af; margin: 4px 0; }
  .page-row       { display: flex; align-items: center; gap: 6px;
                    border: 1px solid #e5e7eb; border-radius: 6px; overflow: hidden; }
  .page-row:hover { border-color: #c7d2fe; }
  .page-row-main  { flex: 1; display: flex; align-items: center; justify-content: space-between;
                    padding: 8px 12px; background: none; border: none; cursor: pointer; text-align: left;
                    min-width: 0; }
  .page-row-main:hover { background: #f5f3ff; }
  .page-name      { font-size: 13px; font-weight: 600; color: #111; }
  .page-url       { font-size: 11px; color: #9ca3af; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 180px; }
  .page-delete    { flex-shrink: 0; padding: 8px 10px; background: none; border: none;
                    border-left: 1px solid #e5e7eb; cursor: pointer; font-size: 14px;
                    color: #9ca3af; line-height: 1; }
  .page-delete:hover { background: #fef2f2; color: #dc2626; }

  /* url bar */
  .url-bar      { display: flex; align-items: center; gap: 10px; padding: 8px 20px;
                  background: #f0fdf4; border-bottom: 1px solid #bbf7d0; font-size: 12px; }
  .url-label    { color: #166534; font-weight: 600; }
  .url-link     { color: #15803d; text-decoration: underline; flex: 1; }
  .url-copy     { padding: 4px 10px; background: #16a34a; color: #fff; border: none;
                  border-radius: 4px; font-size: 11px; cursor: pointer; }
  .error-bar    { padding: 8px 20px; background: #fef2f2; border-bottom: 1px solid #fecaca;
                  font-size: 12px; color: #b91c1c; }

  /* builder body */
  .builder-body { display: flex; flex: 1; overflow: hidden; }
</style>
