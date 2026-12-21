<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0

  A published search page: theme variables on the root, then the layout's
  regions in order (docs/style.md §2). Each section is drawn by its own
  component (components/sections); this file only places them.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import type { PageConfig } from '../../lib/types.js';
  import { withDefaults } from '../../lib/types.js';
  import type { Region, Section } from '../../lib/layout/schema.js';
  import { resolveLayout } from '../../lib/layout/legacy.js';
  import SectionHost from '../sections/SectionHost.svelte';
  import PipelineTabs from './PipelineTabs.svelte';
  import FilterDrawer from './FilterDrawer.svelte';
  import ChatWidget from './ChatWidget.svelte';
  import QuickView from './QuickView.svelte';
  import {
    init, load, loadFacets, loadAffinityDimensions, loadImageSearchAvailability, loadPriceAvailability,
  } from '../../lib/controller/searchController.js';
  import { activeChat } from '../../lib/stores/searchStore.js';
  import { queryText, searchDestination } from '../../lib/stores/searchBoxStore.js';
  import { pageConfig, pageView } from '../../lib/stores/pageViewStore.js';
  import { readQueryFromUrl } from '../../lib/helpers/urlSync.js';
  import { themeStyle } from '../../lib/helpers/themeHelper.js';
  import { customCssTag } from '../../lib/styles/customCss.js';
  import { rails as railStore } from '../../lib/stores/railStore.js';
  import type { Rails } from '../../lib/rails/loadRails.js';

  export let config: PageConfig;
  /** In a site: path of the site's search page, where header searches go from other pages. */
  export let searchPath = '';
  /** Product rail results, loaded when the page was rendered (lib/rails/loadRails.ts). */
  export let rails: Rails = {};
  $: railStore.set(rails);

  $: cfg = withDefaults(config);
  $: pageConfig.set(cfg);
  $: layout = resolveLayout(cfg);
  // Theme variables go in the isp-theme layer, not an inline style, so site and page
  // custom CSS can override them (docs/style.md §4.5). Values are sanitised by themeStyle.
  $: themeVars = themeStyle(cfg.theme, cfg.accent_color).replace(/</g, '\\3c ');
  $: themeCss  = `<style data-isp-theme>@layer isp-theme { .isp-page { ${themeVars} } }</style>`;
  $: themePkgCss = customCssTag(cfg.theme_css, 'isp-theme', 'theme');
  $: siteCss   = customCssTag(cfg.site_css, 'isp-site', 'site');
  $: pageCss   = customCssTag(cfg.custom_css, 'isp-page', 'page');
  $: searchDestination.set(searchPath);

  $: regions = groupByRegion(layout.sections);
  $: asideSide = layout.aside;
  // The aside/main row (with pipeline tabs above it) shows when either region has a visible section.
  $: showBody = [...regions.aside, ...regions.main].some(s => s.visible);

  const BEFORE_BODY: Region[] = ['top', 'lead'];
  const AFTER_BODY:  Region[] = ['tail', 'bottom'];

  function groupByRegion(sections: Section[]): Record<Region, Section[]> {
    const out: Record<Region, Section[]> = { top: [], lead: [], aside: [], main: [], tail: [], bottom: [] };
    for (const s of sections) if (s.region) out[s.region].push(s);
    return out;
  }

  onMount(() => {
    if (cfg.kind === 'content') return;     // nothing to search; the header box goes to searchPath
    init(cfg);
    queryText.set(readQueryFromUrl());
    load($queryText);
    loadFacets();
    loadAffinityDimensions();
    if ($pageView?.feat.image_search) loadImageSearchAvailability();
    loadPriceAvailability();
  });
</script>

{@html themeCss}
{@html themePkgCss}
{@html siteCss}
{@html pageCss}
<div class="page isp-page">

  {#each BEFORE_BODY as region}
    <div class="isp-region isp-region--{region}">
      {#each regions[region] as section (section.id)}<SectionHost {section} />{/each}
    </div>
  {/each}

  {#if showBody}
    {#if $pageView?.pipelineTabs}<PipelineTabs />{/if}
    <div class="body-layout" class:after-tabs={$pageView?.pipelineTabs}>
      {#if asideSide === 'left'}
        {#each regions.aside as section (section.id)}<SectionHost {section} />{/each}
      {/if}
      <main class="grid-area isp-region--main">
        {#each regions.main as section (section.id)}<SectionHost {section} />{/each}
      </main>
      {#if asideSide === 'right'}
        {#each regions.aside as section (section.id)}<SectionHost {section} />{/each}
      {/if}
    </div>
  {/if}

  {#each AFTER_BODY as region}
    <div class="isp-region isp-region--{region}">
      {#each regions[region] as section (section.id)}<SectionHost {section} />{/each}
    </div>
  {/each}

{#if $activeChat && $pageView}
  <!-- A pipeline page's chat follows the tab; another source starts a new conversation. -->
  {#key $activeChat.indexId}
    <ChatWidget indexId={$activeChat.indexId} chat={$activeChat.chat} prepare={$activeChat.prepare}
                card={$pageView.card} accent={$pageView.accent} quickView={$pageView.feat.quick_view} />
  {/key}
{/if}

{#if $pageView?.feat.quick_view}
  <QuickView card={$pageView.card} accent={$pageView.accent} />
{/if}

<FilterDrawer />
</div>

<style>
  /* Colours, width, font, density and card look come from the page's theme settings
     as CSS variables (lib/helpers/themeHelper.ts → themeStyle). */
  .page {
    --radius:      10px;
    --shadow-pop:  0 12px 32px #1118271a, 0 2px 6px #1118270d;

    min-height:100vh; display:flex; flex-direction:column;
    font-family:var(--font); color:var(--text); background:var(--bg);
    -webkit-font-smoothing:antialiased;
  }
  /* Regions take no box, so sections sit directly in the page's column. */
  .isp-region { display:contents; }

  .body-layout  { display:flex; flex:1; gap:var(--section-pad); width:100%; max-width:var(--content-max); margin:0 auto; padding:var(--section-pad) var(--side-pad); box-sizing:border-box; }
  .body-layout.after-tabs { padding-top:20px; }
  .grid-area    { flex:1; min-width:0; }

  @media (max-width:900px) {
    .body-layout   { padding:var(--section-pad) min(var(--side-pad), 24px); }
  }
  @media (max-width:600px) {
    .body-layout   { padding:16px min(var(--side-pad), 16px); }
  }
</style>
