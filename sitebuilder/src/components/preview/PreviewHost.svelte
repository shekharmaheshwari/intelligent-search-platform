<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Inside the builder's preview iframe: waits for the draft config from the
  parent window (same origin only) and renders the published page with it.
  Changes that need a new search (source, facets, page size, features, tabs)
  remount it; looks, layout and text update live.
-->
<script lang="ts">
  import { afterUpdate, onMount } from 'svelte';
  import SearchPage from '../renderer/SearchPage.svelte';
  import type { PageConfig } from '../../lib/types.js';
  import { safeColor, themeFontsHref } from '../../lib/helpers/themeHelper.js';
  import { PREVIEW_ACTION, PREVIEW_FOCUS, PREVIEW_MESSAGE, PREVIEW_READY, PREVIEW_SELECT } from '../../lib/preview/previewProtocol.js';
  import SectionToolbar from './SectionToolbar.svelte';
  import type { PageAction, SectionTools } from '../../lib/controller/pageEditController.js';
  import { focusSection } from '../../lib/preview/focusSection.js';
  import { previewMode } from '../../lib/stores/previewStore.js';
  import { findRails, type Rails } from '../../lib/rails/loadRails.js';
  import { BROWSER_API, railsForPage } from '../../lib/rails/serverRails.js';

  previewMode.set(true);

  let config: PageConfig | null = null;

  $: sourceKey = config ? JSON.stringify([config.index_id, config.pipeline_id, config.facets, config.grid?.per_page,
                                          config.features, config.tabs, config.card]) : '';
  $: fontUrl = config ? themeFontsHref(config.theme) : null;
  $: if (config) document.body.style.background = safeColor(config.theme?.background, '#f7f7f9');

  // Product rails search once their settings stop changing (same bounds and cache as published pages).
  let rails: Rails = {};
  let railTimer: ReturnType<typeof setTimeout>;
  $: railKey = config?.layout ? JSON.stringify([findRails(config.layout.sections).map(s => [s.id, s.content]),
                                                config.card, config.index_id, config.pipeline_id]) : '';
  $: scheduleRails(railKey);
  function scheduleRails(key: string) {
    clearTimeout(railTimer);
    if (!key || !config) { rails = {}; return; }
    const cfg = config;
    railTimer = setTimeout(async () => { rails = await railsForPage(BROWSER_API, cfg, 'preview'); }, 400);
  }

  // Outlined again after every draft change, since a redraw can replace the section.
  let focusId: string | null = null;
  let tools: SectionTools | null = null;
  let scrollDue = false;
  let clickedId: string | null = null;
  function applyFocus() { if (focusSection(focusId, scrollDue)) scrollDue = false; }
  afterUpdate(applyFocus);

  function onMessage(e: MessageEvent) {
    if (e.origin !== window.location.origin || e.source !== window.parent) return;
    const data = e.data as { type?: string; config?: PageConfig; id?: string | null; tools?: SectionTools | null };
    if (data?.type === PREVIEW_MESSAGE && data.config) config = data.config;
    if (data?.type === PREVIEW_FOCUS) {
      if ((data.id ?? null) !== focusId) scrollDue = !!data.id && data.id !== clickedId;   // clicked here: already in view
      focusId = data.id ?? null;
      tools = data.tools ?? null;
      clickedId = null;
      applyFocus();
    }
  }

  /** A click picks the section to edit. Links don't leave the preview; other controls still work. */
  function onClick(e: MouseEvent) {
    const el = e.target as Element | null;
    if (el?.closest('a[href]')) e.preventDefault();
    const id = el?.closest('[data-section]')?.getAttribute('data-section');
    if (!id || id === focusId) return;
    clickedId = id;
    window.parent?.postMessage({ type: PREVIEW_SELECT, id }, window.location.origin);
  }

  function onAction(e: CustomEvent<PageAction>) {
    window.parent?.postMessage({ type: PREVIEW_ACTION, id: focusId, change: e.detail }, window.location.origin);
  }

  onMount(() => {
    document.addEventListener('click', onClick, true);
    window.addEventListener('message', onMessage);
    window.parent?.postMessage({ type: PREVIEW_READY }, window.location.origin);
    return () => { window.removeEventListener('message', onMessage); document.removeEventListener('click', onClick, true); };
  });
</script>

<svelte:head>
  {#if fontUrl}<link rel="stylesheet" href={fontUrl} />{/if}
</svelte:head>

{#if config && (config.index_id || config.pipeline_id || config.kind === 'content')}
  {#key sourceKey}<SearchPage {config} {rails} />{/key}
  {#if focusId && tools}<SectionToolbar id={focusId} {tools} on:action={onAction} />{/if}
{:else}
  <p class="empty">Choose an index or pipeline to preview the page.</p>
{/if}

<style>
  :global([data-placeholder="true"])::before { content:'Sample: not live yet'; display:block; width:max-content; margin:8px 16px 0; padding:3px 10px;
    border-radius:999px; background:#fef3c7; color:#92400e; font:600 12px system-ui, sans-serif; }
  :global([data-preview-focus] > *) { outline:3px solid #6366f1; outline-offset:-3px; }
  .empty { padding:40px; font:14px system-ui, sans-serif; color:#6b7280; }
</style>
