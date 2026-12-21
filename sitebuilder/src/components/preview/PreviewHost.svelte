<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Inside the builder's preview iframe: waits for the draft config from the
  parent window (same origin only) and renders the published page with it.
  Changes that need a new search (source, facets, page size, features, tabs)
  remount it; looks, layout and text update live.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import SearchPage from '../renderer/SearchPage.svelte';
  import type { PageConfig } from '../../lib/types.js';
  import { safeColor, themeFontsHref } from '../../lib/helpers/themeHelper.js';
  import { PREVIEW_MESSAGE, PREVIEW_READY } from '../../lib/preview/previewProtocol.js';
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

  function onMessage(e: MessageEvent) {
    if (e.origin !== window.location.origin || e.source !== window.parent) return;
    const data = e.data as { type?: string; config?: PageConfig };
    if (data?.type === PREVIEW_MESSAGE && data.config) config = data.config;
  }

  onMount(() => {
    window.addEventListener('message', onMessage);
    window.parent?.postMessage({ type: PREVIEW_READY }, window.location.origin);
    return () => window.removeEventListener('message', onMessage);
  });
</script>

<svelte:head>
  {#if fontUrl}<link rel="stylesheet" href={fontUrl} />{/if}
</svelte:head>

{#if config && (config.index_id || config.pipeline_id || config.kind === 'content')}
  {#key sourceKey}<SearchPage {config} {rails} />{/key}
{:else}
  <p class="empty">Choose an index or pipeline to preview the page.</p>
{/if}

<style>
  .empty { padding:40px; font:14px system-ui, sans-serif; color:#6b7280; }
</style>
