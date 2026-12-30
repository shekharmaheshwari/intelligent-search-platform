<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import type { PageConfig, Suggestion, SearchMode, SortKey } from '../../lib/types.js';
  import { withDefaults } from '../../lib/types.js';
  import GenericProductCard from './GenericProductCard.svelte';
  import ChatWidget from './ChatWidget.svelte';
  import AIOverview from './AIOverview.svelte';
  import QuickView from './QuickView.svelte';
  import FacetList from './FacetList.svelte';
  import SuggestionList from './SuggestionList.svelte';
  import {
    init, load, loadFacets, loadAffinityDimensions, loadImageSearchAvailability, loadPriceAvailability, clearFilters, goToPage,
    debouncedSuggest, cancelSuggest, navigateSugg, matchSuggestion, closeSugg, recordClick, sourceOf,
    setMode, setSort, setImage, setTab, overviewIndex, loadOnTab,
  } from '../../lib/controller/searchController.js';
  import {
    items, total, totalPages, page, query, loading, error,
    activeFilters, priceBands, sort, mode, suggestions, showSugg, activeSuggIdx,
    imageQuery, imageSearchAvailable, priceAvailable, quickViewItem, tabs, activeTab, shownFacets, activeChat, facets, sidebarColumn,
  } from '../../lib/stores/searchStore.js';
  import { effectiveCard, effectiveFeatures } from '../../lib/search/pageSource.js';
  import { recordView } from '../../lib/services/actionHistoryService.js';
  import { readQueryFromUrl, readTabFromUrl } from '../../lib/helpers/urlSync.js';
  import { themeStyle, safeImage } from '../../lib/helpers/themeHelper.js';
  import { customCssTag } from '../../lib/styles/customCss.js';
  import PageBanner from './PageBanner.svelte';
  import StoreFooter from './StoreFooter.svelte';
  import NavLinks from './NavLinks.svelte';
  import CartIcon from './CartIcon.svelte';
  import { productHref, rememberSearch } from '../../lib/pdp/pdpLinks.js';
  import { validateImageFile, fileToSearchDataUrl, imageFromTransfer, ACCEPTED_IMAGE_TYPES } from '../../lib/helpers/imageUpload.js';

  export let config: PageConfig;
  /** The published page's id; the cart needs it to price items. Empty in the builder preview. */
  export let pageId = '';

  $: cfg = withDefaults(config);
  // Pipeline pages read cards from each source's mapping and drop one-index features.
  $: feat = effectiveFeatures(cfg);
  $: card = effectiveCard(cfg);
  // Read again once results arrive: on first render the search source isn't set up yet,
  // and on an index page the tab never changes to trigger another read.
  $: overviewFor = ($items, overviewIndex($activeTab));

  let drawerOpen = false;
  let queryLocal = '';
  let fileEl: HTMLInputElement;
  let navFileEl: HTMLInputElement;
  let imageError = '';
  let preparingImage = false;
  let dragOver = false;

  const MODES: { value: SearchMode; label: string; tip: string }[] = [
    { value: 'hybrid',   label: 'Hybrid',   tip: 'Keyword + meaning combined' },
    { value: 'semantic', label: 'Semantic', tip: 'Meaning-based search' },
    { value: 'lexical',  label: 'Keyword',  tip: 'Exact keyword matching' },
  ];
  const SORTS: { key: SortKey; label: string }[] = [
    { key: 'relevance',  label: 'Relevance' },
    { key: 'price_asc',  label: 'Price: Low to High' },
    { key: 'price_desc', label: 'Price: High to Low' },
    { key: 'popularity', label: 'Popularity' },
  ];

  $: perPage = cfg.grid.per_page ?? 12;
  $: activeFilterCount = Object.values($activeFilters).reduce((s, v) => s + v.length, 0) + $priceBands.length;
  $: visibleBlocks = cfg.blocks.filter(b => b.visible);
  $: accent = cfg.accent_color;
  $: pageStyle = themeStyle(cfg.theme, accent);
  // Theme variables go in a <style> (not inline) so the page's custom CSS, after it, can override them.
  $: themeCss  = `<style data-isp-theme>.isp-page { ${pageStyle.replace(/</g, '\\3c ')} }</style>`;
  $: pageCss   = customCssTag(cfg.custom_css);
  $: theme     = cfg.theme;
  $: brand     = cfg.logo_text || cfg.page_title;
  $: logoSrc   = safeImage(theme.logo_image);
  $: heroSrc   = theme.hero_style === 'image' ? safeImage(theme.hero_image) : '';
  // Price filter and price sorts need prices in the index (a website index has none).
  $: showPrice = feat.price_filter && !!card.price_field && $priceAvailable;
  $: sorts = $priceAvailable ? SORTS : SORTS.filter(s => !s.key.startsWith('price_'));
  // The shown tab's facet fields (a pipeline page can set them per tab).
  // The price field gets bands instead of raw value checkboxes.
  $: facetFields = showPrice ? $shownFacets.filter(f => f !== card.price_field) : $shownFacets;
  $: hasSidebar = facetFields.length > 0 || showPrice;
  // Pipeline pages use one layout for every tab: a sidebar column if any tab
  // has filters, none if no tab has — so switching tabs never shifts the results.
  $: pipelineTabs = $tabs.length > 0;
  $: showSidebar = pipelineTabs ? $sidebarColumn : hasSidebar;
  $: anyFacetValues = showPrice || facetFields.some(f => ($facets[f] ?? []).length > 0);
  $: canImage = feat.image_search && $imageSearchAvailable;
  $: from = $total === 0 ? 0 : ($page - 1) * perPage + 1;
  $: to = Math.min($page * perPage, $total);
  $: pageItems = buildPages($page, $totalPages);

  onMount(() => {
    init(cfg);
    queryLocal = readQueryFromUrl();
    if (cfg.pipeline_id) loadOnTab(queryLocal, readTabFromUrl()); else load(queryLocal);
    loadFacets();
    loadAffinityDimensions();
    if (feat.image_search) loadImageSearchAvailability();
    loadPriceAvailability();
  });

  // ── Search ────────────────────────────────────────────────────────────────
  function submit(pinnedHits?: string[]) {
    cancelSuggest();
    load(queryLocal, 1, { pinnedHits });
  }

  function onSearch(e: Event) {
    e.preventDefault();
    const match = matchSuggestion(queryLocal);
    submit(match?.featured_doc_ids?.length ? match.featured_doc_ids : undefined);
  }

  /** What the shopper actually typed — restored when arrowing back above the first suggestion. */
  let typedQuery = '';
  /** Which search box the suggestion list belongs to (both share the same query). */
  let suggFrom: 'hero' | 'nav' = 'hero';

  function onQueryInput(from: 'hero' | 'nav' = 'hero') {
    suggFrom = from;
    typedQuery = queryLocal;
    // With a photo attached, typed words refine the photo — no suggestions.
    if ($imageQuery) return;
    debouncedSuggest(queryLocal.trim());
  }

  function pickSuggestion(s: Suggestion) {
    closeSugg();
    if (s.mode === 'link' && s.url) { window.location.href = s.url; return; }
    queryLocal = s.text;
    submit(s.featured_doc_ids?.length ? s.featured_doc_ids : undefined);
  }

  function onSearchKeydown(e: KeyboardEvent) {
    if (!$showSugg) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      const s = navigateSugg(e.key === 'ArrowDown' ? 1 : -1);
      queryLocal = s ? (s.mode === 'link' ? typedQuery : s.text) : typedQuery;
    } else if (e.key === 'Enter' && $activeSuggIdx >= 0) {
      e.preventDefault();
      pickSuggestion($suggestions[$activeSuggIdx]);
    } else if (e.key === 'Escape') {
      e.preventDefault();               // a search input clears itself on Escape — just close the list
      queryLocal = typedQuery;
      closeSugg();
    }
  }

  function clearSearch() {
    queryLocal = '';
    submit();
  }

  // ── Photo search ──────────────────────────────────────────────────────────
  async function attachImage(file: File | null | undefined) {
    if (!file || !canImage) return;
    const problem = validateImageFile(file);
    if (problem) { imageError = problem; return; }
    imageError = '';
    preparingImage = true;
    try {
      const dataUrl = await fileToSearchDataUrl(file);
      cancelSuggest();
      setImage({ dataUrl, name: file.name || 'Photo' }, queryLocal);
    } catch {
      imageError = "We couldn't open that photo. Try another one.";
    } finally {
      preparingImage = false;
      if (fileEl) fileEl.value = '';          // allow picking the same file again
    }
  }

  function removeImage() {
    imageError = '';
    setImage(null, queryLocal);
  }

  function onPaste(e: ClipboardEvent) {
    const file = imageFromTransfer(e.clipboardData);
    if (file && canImage) { e.preventDefault(); attachImage(file); }
  }

  function onDragOver(e: DragEvent) {
    if (!canImage || !e.dataTransfer?.types.includes('Files')) return;
    e.preventDefault();
    dragOver = true;
  }

  function onDrop(e: DragEvent) {
    dragOver = false;
    const file = imageFromTransfer(e.dataTransfer);
    if (file && canImage) { e.preventDefault(); attachImage(file); }
  }

  function onSortChange(e: Event) {
    setSort((e.currentTarget as HTMLSelectElement).value as SortKey);
  }

  // ── Results ───────────────────────────────────────────────────────────────
  function onCardClick(e: CustomEvent<{ item: Record<string, any>; rank: number }>) {
    const { item, rank } = e.detail;
    recordClick(item, rank);
    recordView(item, card, sourceOf(item));
    if (productHref(cfg, pageId, item)) {
      const tab = $tabs.find(t => t.key === $activeTab);
      rememberSearch(pageId, window.location.search, tab ? { key: tab.key, label: tab.label } : null);
      return;
    }
    if (feat.quick_view) quickViewItem.set(item);
  }

  type PageItem = { kind: 'page'; n: number } | { kind: 'gap'; key: string };
  function buildPages(current: number, last: number): PageItem[] {
    if (last <= 1) return [];
    const nums = [...new Set([1, 2, current - 1, current, current + 1, last - 1, last])]
      .filter(p => p >= 1 && p <= last)
      .sort((a, b) => a - b);
    const out: PageItem[] = [];
    nums.forEach((n, i) => {
      if (i > 0 && n - nums[i - 1] > 1) out.push({ kind: 'gap', key: `gap-${n}` });
      out.push({ kind: 'page', n });
    });
    return out;
  }

  function colsCss(grid: PageConfig['grid']) {
    return `--cols-d:${grid.desktop}; --cols-t:${grid.tablet}; --cols-m:${grid.mobile}`;
  }
</script>

{@html themeCss}{@html pageCss}
<div class="page isp-page">

  {#if theme.announcement.trim()}
    <div class="announce" role="note">{theme.announcement}</div>
  {/if}

  {#each visibleBlocks as block (block.id)}

    {#if block.type === 'nav'}
      <nav class="nav" data-isp-block={block.id}>
        <span class="nav-logo">
          {#if logoSrc && theme.show_logo}<img class="logo-img" src={logoSrc} alt={theme.show_logo_text ? '' : brand} />{/if}
          {#if theme.show_logo_text}<span>{brand}</span>{/if}
        </span>
        <NavLinks links={cfg.nav_links} />
        {#if theme.nav_search}
          <form class="nav-search" class:drag-over={dragOver} on:submit={onSearch} role="search"
                on:dragover={onDragOver} on:dragleave={() => (dragOver = false)} on:drop={onDrop}>
            {#if $imageQuery}
              <span class="img-chip nav-chip" title={$imageQuery.name}>
                <img src={$imageQuery.dataUrl} alt="Search photo" />
                <button type="button" class="img-chip-x" on:click={removeImage} aria-label="Remove photo">✕</button>
              </span>
            {/if}
            <input type="search" placeholder={$imageQuery ? 'Refine the photo…' : 'Search…'} aria-label="Search"
                   bind:value={queryLocal}
                   on:input={() => onQueryInput('nav')}
                   on:keydown={onSearchKeydown}
                   on:paste={onPaste}
                   on:blur={() => setTimeout(() => closeSugg(), 150)}
                   autocomplete="off" aria-autocomplete="list" aria-controls="nav-suggestions"
                   aria-expanded={$showSugg && suggFrom === 'nav'} />
            {#if canImage}
              <button type="button" class="nav-camera" on:click={() => navFileEl.click()}
                      disabled={preparingImage} title="Search with a photo" aria-label="Search with a photo">
                {preparingImage ? '…' : '📷'}
              </button>
              <input bind:this={navFileEl} type="file" accept={ACCEPTED_IMAGE_TYPES.join(',')} hidden
                     on:change={e => attachImage(e.currentTarget.files?.[0])} />
            {/if}
            <button type="submit" aria-label="Search">→</button>
            {#if $showSugg && suggFrom === 'nav'}
              <SuggestionList id="nav-suggestions" align="right" on:pick={e => pickSuggestion(e.detail)} />
            {/if}
          </form>
        {/if}
        {#if feat.add_to_cart}<CartIcon />{/if}
      </nav>

    {:else if block.type === 'search'}
      <div data-isp-block={block.id} class="search-hero hero-{heroSrc ? 'image' : theme.hero_style === 'image' ? 'gradient' : theme.hero_style === 'custom' ? 'accent' : theme.hero_style}">
        {#if heroSrc}<img class="hero-bg" src={heroSrc} alt="" aria-hidden="true" />{/if}
        {#if theme.hero_title.trim() || theme.hero_subtitle.trim()}
          <div class="hero-text">
            {#if theme.hero_title.trim()}<h1 class="hero-title">{theme.hero_title}</h1>{/if}
            {#if theme.hero_subtitle.trim()}<p class="hero-sub">{theme.hero_subtitle}</p>{/if}
          </div>
        {/if}
        <div class="search-wrap" class:drag-over={dragOver}
             on:dragover={onDragOver} on:dragleave={() => (dragOver = false)} on:drop={onDrop}
             role="search">
          <form class="search-form" on:submit={onSearch}>
            <div class="search-field">
              {#if $imageQuery}
                <span class="img-chip" title={$imageQuery.name}>
                  <img src={$imageQuery.dataUrl} alt="Search photo" />
                  <button type="button" class="img-chip-x" on:click={removeImage} aria-label="Remove photo">✕</button>
                </span>
              {/if}
              <input class="search-input" type="search"
                     placeholder={$imageQuery ? 'Add words to refine the photo…' : `Search ${cfg.page_title}…`}
                     aria-label="Search"
                     bind:value={queryLocal}
                     on:input={() => onQueryInput('hero')}
                     on:keydown={onSearchKeydown}
                     on:paste={onPaste}
                     on:blur={() => setTimeout(() => closeSugg(), 150)}
                     autocomplete="off" />
              {#if queryLocal}
                <button type="button" class="icon-btn" on:click={clearSearch} aria-label="Clear search">✕</button>
              {/if}
              {#if canImage}
                <button type="button" class="icon-btn" on:click={() => fileEl.click()}
                        disabled={preparingImage} title="Search with a photo" aria-label="Search with a photo">
                  {preparingImage ? '…' : '📷'}
                </button>
                <input bind:this={fileEl} type="file" accept={ACCEPTED_IMAGE_TYPES.join(',')} hidden
                       on:change={e => attachImage(e.currentTarget.files?.[0])} />
              {/if}
            </div>
            <button class="search-btn" type="submit">Search</button>
          </form>
          {#if $showSugg && suggFrom === 'hero'}
            <SuggestionList id="hero-suggestions" on:pick={e => pickSuggestion(e.detail)} />
          {/if}
        </div>
        {#if imageError}<p class="img-error">{imageError}</p>{/if}
        {#if feat.show_mode_toggle && !$imageQuery}
          <div class="mode-toggle" role="radiogroup" aria-label="Search mode">
            {#each MODES as m}
              <button role="radio" aria-checked={$mode === m.value} title={m.tip}
                      class:mode-on={$mode === m.value} on:click={() => setMode(m.value)}>{m.label}</button>
            {/each}
          </div>
        {/if}
      </div>

    {:else if block.type === 'grid'}
      <!-- Pipeline tabs span the sidebar and the results, so they never move. -->
      {#if pipelineTabs}
        <div class="tabs-row" data-isp-block={block.id}>
          <div class="result-tabs" role="tablist" aria-label="Results by source">
            {#each $tabs as t (t.key)}
              <button role="tab" class="result-tab" class:tab-on={t.key === $activeTab}
                      aria-selected={t.key === $activeTab} disabled={$loading && t.key !== $activeTab}
                      on:click={() => setTab(t.key)}
                      title={t.error ? `${t.label} is unavailable right now` : undefined}>
                {t.label}
                <span class="tab-count">{t.error ? '–' : t.found.toLocaleString()}</span>
              </button>
            {/each}
          </div>
        </div>
      {/if}
      <div class="body-layout" class:after-tabs={pipelineTabs} data-isp-block={block.id}>

        {#if showSidebar}
          <aside class="sidebar desktop-only">
            {#if activeFilterCount > 0}
              <button class="sidebar-clear" on:click={clearFilters}>Clear all filters ({activeFilterCount})</button>
            {/if}
            <FacetList fields={facetFields} {showPrice} />
            {#if !anyFacetValues && !$loading}
              <p class="sidebar-empty">No filters for this tab.</p>
            {/if}
          </aside>
        {/if}

        <main class="grid-area">

          <div class="toolbar">
            <p class="result-range">
              {#if $loading}Searching…
              {:else if $total > 0}
                Showing {from}–{to} of {$total}{#if $imageQuery}{' '}visually similar{/if}{#if $query}{' '}for “{$query}”{/if}
              {/if}
            </p>
            <div class="toolbar-right">
              {#if showSidebar}
                <button class="hamburger-btn tablet-only" on:click={() => (drawerOpen = true)}>
                  ☰ Filters
                  {#if activeFilterCount > 0}<span class="filter-badge">{activeFilterCount}</span>{/if}
                </button>
              {/if}
              {#if feat.sort}
                <label class="sort">
                  <span>Sort</span>
                  <span class="sort-select">
                    <select value={$sort} on:change={onSortChange}>
                      {#each sorts as s}<option value={s.key}>{s.label}</option>{/each}
                    </select>
                  </span>
                </label>
              {/if}
            </div>
          </div>

          {#if feat.ai_overview && !$error && overviewFor}
            {#key overviewFor}
              <AIOverview indexId={overviewFor} {accent} quickView={feat.quick_view} />
            {/key}
          {/if}

          {#if $error}
            <div class="error" role="alert">
              <p>{$error}</p>
              <button on:click={() => load($query, $page)}>Try again</button>
            </div>
          {:else if $loading && $items.length === 0}
            <div class="loading">Loading…</div>
          {:else if $items.length === 0}
            <div class="empty">
              No results found{#if $query}{" "}for “{$query}”{/if}.
              {#if activeFilterCount > 0}<button class="link-btn" on:click={clearFilters}>Clear filters</button>{/if}
            </div>
          {:else}
            <div class="product-grid" class:is-loading={$loading} style={colsCss(cfg.grid)}>
              {#each $items as item, i (`${item.__source ?? ''}:${item.id ?? i}`)}
                <GenericProductCard
                  {item}
                  {card}
                  {accent}
                  quickView={feat.quick_view}
                  cartPageId={feat.add_to_cart ? pageId : ''}
                  cartIndexId={item.__source ?? cfg.index_id}
                  productUrl={productHref(cfg, pageId, item)}
                  rank={($page - 1) * perPage + i}
                  on:cardclick={onCardClick}
                />
              {/each}
            </div>
            {#if pageItems.length}
              <nav class="pagination" aria-label="Pagination">
                <button disabled={$page <= 1} on:click={() => goToPage($page - 1)}>← Prev</button>
                {#each pageItems as p (p.kind === 'page' ? p.n : p.key)}
                  {#if p.kind === 'gap'}
                    <span class="page-gap">…</span>
                  {:else}
                    <button class="page-num" class:page-on={p.n === $page} aria-current={p.n === $page ? 'page' : undefined}
                            on:click={() => goToPage(p.n)}>{p.n}</button>
                  {/if}
                {/each}
                <button disabled={$page >= $totalPages} on:click={() => goToPage($page + 1)}>Next →</button>
              </nav>
            {/if}
          {/if}
        </main>
      </div>

    {:else if block.type === 'banner' && block.banner}
      <PageBanner banner={block.banner} blockId={block.id} />

    {:else if block.type === 'footer'}
      <StoreFooter config={cfg} blockId={block.id} />
    {/if}

  {/each}

{#if $activeChat}
  <!-- A pipeline page's chat follows the tab; another source starts a new conversation. -->
  {#key $activeChat.indexId}
    <ChatWidget indexId={$activeChat.indexId} chat={$activeChat.chat} prepare={$activeChat.prepare}
                {card} {accent} quickView={feat.quick_view} />
  {/key}
{/if}

{#if feat.quick_view}
  <QuickView {card} {accent} />
{/if}

<!-- Filter drawer (mobile/tablet) -->
{#if drawerOpen}
  <div class="drawer-overlay" on:click={() => (drawerOpen = false)} role="presentation"></div>
  <div class="drawer drawer-open">
    <div class="drawer-header">
      <span class="drawer-title">Filters</span>
      {#if activeFilterCount > 0}
        <button class="drawer-clear" on:click={clearFilters}>Clear all</button>
      {/if}
      <button class="drawer-close" on:click={() => (drawerOpen = false)} aria-label="Close filters">✕</button>
    </div>
    <div class="drawer-body">
      <FacetList fields={facetFields} {showPrice} />
    </div>
    <div class="drawer-footer">
      <button class="drawer-apply" on:click={() => (drawerOpen = false)}>
        Show {$total} results
      </button>
    </div>
  </div>
{/if}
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

  /* nav */
  .nav        { position:sticky; top:0; z-index:200; display:flex; align-items:center; gap:24px; padding:14px max(var(--side-pad), 16px);
                background:color-mix(in srgb, var(--nav-bg) 90%, transparent); backdrop-filter:saturate(1.6) blur(12px);
                color:var(--nav-fg); border-bottom:1px solid var(--nav-border); }
  .nav-logo   { display:flex; align-items:center; gap:10px; min-width:0; font-size:18px; font-weight:800; letter-spacing:-0.02em;
                color:var(--nav-logo); white-space:nowrap; }
  /* Cart icon sits at the right end of the header, after the search box when there is one. */
  .nav > :global(.cart) { margin-left:auto; }
  .nav-search + :global(.cart) { margin-left:4px; }
  .nav-search { position:relative; display:flex; flex:1; max-width:380px; margin-left:auto; background:color-mix(in srgb, var(--nav-fg) 8%, var(--nav-bg));
                border:1px solid transparent; border-radius:var(--btn-radius); transition:border-color 0.15s, background 0.15s; }
  .nav-search:focus-within { background:color-mix(in srgb, var(--nav-fg) 4%, var(--nav-bg)); border-color:color-mix(in srgb, var(--nav-fg) 35%, var(--nav-bg)); }
  .nav-search input  { flex:1; min-width:0; padding:8px 4px 8px 16px; border:none; background:none; font-size:13px; outline:none; color:var(--nav-fg); }
  .nav-search input::placeholder { color:var(--nav-fg); opacity:0.55; }
  .nav-search button { padding:8px 14px; background:none; border:none; color:var(--nav-fg); opacity:0.7; cursor:pointer; font-size:14px; }
  .nav-search button:hover { opacity:1; }
  .nav-search .nav-camera { padding:8px 6px; }
  .nav-search .nav-chip { width:26px; height:26px; margin:auto 0 auto 6px; }
  .nav-search .nav-chip .img-chip-x { padding:0; opacity:1; color:#fff; font-size:9px; }
  .nav-search.drag-over { border-color:var(--accent); }
  .logo-img   { display:block; height:var(--logo-h); width:auto; max-width:220px; object-fit:contain; }
  .announce   { padding:9px max(var(--side-pad), 16px); background:var(--announce-bg); color:var(--announce-fg);
                font-size:13px; font-weight:500; text-align:center; line-height:1.4; }

  /* search hero */
  .search-hero  { position:relative; z-index:20; padding:40px 32px 32px; border-bottom:1px solid var(--border); }
  .hero-gradient { background:linear-gradient(180deg, color-mix(in srgb, var(--accent) 7%, var(--surface)) 0%, var(--surface) 100%); }
  .hero-plain    { background:var(--surface); }
  .hero-accent   { background:var(--hero-bg); border-bottom-color:transparent; }
  .hero-image    { padding-top:72px; padding-bottom:64px; border-bottom-color:transparent; background:#111; }
  .hero-bg       { position:absolute; inset:0; z-index:-2; width:100%; height:100%; object-fit:cover; }
  .hero-image::before { content:''; position:absolute; inset:0; z-index:-1; background:linear-gradient(180deg, #0000004d, #00000080); }
  .hero-text     { max-width:720px; margin:0 auto 22px; text-align:center; }
  .hero-title    { margin:0; font-size:clamp(26px, 4vw, 40px); font-weight:800; letter-spacing:-0.02em; line-height:1.15; color:var(--text); }
  .hero-sub      { margin:8px 0 0; font-size:16px; line-height:1.5; color:var(--text-muted); }
  .hero-accent .hero-title, .hero-accent .hero-sub { color:var(--hero-fg); }
  .hero-accent .hero-sub { opacity:0.85; }
  .hero-image .hero-title, .hero-image .hero-sub   { color:#fff; }
  .hero-image .hero-sub  { opacity:0.9; }
  .search-wrap  { position:relative; max-width:640px; margin:0 auto; border-radius:var(--btn-radius); }
  .drag-over    { outline:2px dashed var(--accent); outline-offset:6px; }
  .search-form  { display:flex; align-items:center; gap:6px; padding:6px; background:var(--surface);
                  border:1px solid var(--border); border-radius:var(--btn-radius); box-shadow:0 4px 16px #1118270a;
                  transition:border-color 0.15s, box-shadow 0.15s; }
  .search-form:focus-within { border-color:var(--accent); box-shadow:0 0 0 4px color-mix(in srgb, var(--accent) 15%, transparent); }
  .search-field { flex:1; min-width:0; display:flex; align-items:center; gap:4px; padding:0 4px 0 14px; }
  .nav-search input::-webkit-search-cancel-button,
  .search-input::-webkit-search-cancel-button { -webkit-appearance:none; display:none; }  /* we draw our own ✕ */
  .search-input { flex:1; min-width:0; padding:10px 4px; border:none; font-size:15px; outline:none; background:none; color:var(--text); }
  .icon-btn     { flex:none; width:34px; height:34px; border:none; border-radius:50%; background:none;
                  color:var(--text-muted); font-size:14px; cursor:pointer; }
  .icon-btn:hover { background:var(--surface-sunken); color:var(--text); }
  .search-btn   { flex:none; padding:11px 26px; border:none; background:var(--accent); color:var(--on-accent); font-size:14px; font-weight:600;
                  border-radius:var(--btn-radius); cursor:pointer; transition:filter 0.15s; }
  .search-btn:hover { filter:brightness(1.08); }
  .img-chip     { position:relative; flex:none; width:34px; height:34px; }
  .img-chip img { width:100%; height:100%; object-fit:cover; border-radius:8px; }
  .img-chip-x   { position:absolute; top:-6px; right:-6px; width:16px; height:16px; border:none; border-radius:50%;
                  background:var(--text); color:#fff; font-size:9px; cursor:pointer; line-height:16px; padding:0; }
  .img-error    { max-width:640px; margin:10px auto 0; font-size:13px; color:#b91c1c; text-align:center; }

  .mode-toggle  { display:flex; justify-content:center; gap:6px; margin-top:16px; }
  .mode-toggle button { padding:6px 14px; border:1px solid var(--border); border-radius:var(--btn-radius); background:var(--surface);
                        font-size:12px; font-weight:500; color:var(--text-muted); cursor:pointer; }
  .mode-toggle button:hover { color:var(--text); }
  .mode-toggle .mode-on, .mode-toggle .mode-on:hover { background:var(--accent); border-color:var(--accent); color:var(--on-accent); }


  /* body layout */
  .body-layout  { display:flex; flex:1; gap:var(--section-pad); width:100%; max-width:var(--content-max); margin:0 auto; padding:var(--section-pad) var(--side-pad); box-sizing:border-box; }

  /* desktop sidebar */
  .sidebar      { width:240px; flex-shrink:0; align-self:flex-start; position:sticky; top:84px;
                  max-height:calc(100vh - 104px); overflow-y:auto; padding:20px;
                  background:var(--surface); border:1px solid var(--border); border-radius:var(--radius-card); box-sizing:border-box; }
  .sidebar-clear { width:100%; margin-bottom:16px; padding:8px 10px; border:1px solid var(--border); border-radius:var(--radius);
                   background:var(--surface); font-size:12px; font-weight:500; color:var(--text); cursor:pointer; }
  .sidebar-clear:hover { border-color:var(--accent); color:var(--accent); }

  /* pipeline tabs (one per source, plus All): a full-width row above the sidebar and results */
  .tabs-row     { width:100%; max-width:var(--content-max); margin:0 auto; padding:var(--section-pad) var(--side-pad) 0; box-sizing:border-box; }
  .body-layout.after-tabs { padding-top:20px; }
  .result-tabs  { display:flex; gap:4px; border-bottom:1px solid var(--border); overflow-x:auto; scrollbar-width:none; }
  .sidebar-empty { margin:0; font-size:13px; color:var(--text-muted); }
  .result-tab   { flex-shrink:0; display:inline-flex; align-items:center; gap:8px; padding:10px 16px; margin-bottom:-1px;
                  background:none; border:none; border-bottom:2px solid transparent; font:inherit; font-size:14px; font-weight:500;
                  color:var(--text-muted); cursor:pointer; white-space:nowrap; }
  .result-tab:hover:not(:disabled) { color:var(--text); }
  .result-tab.tab-on { color:var(--accent); border-bottom-color:var(--accent); font-weight:600; }
  .result-tab:disabled { cursor:default; opacity:0.6; }
  .tab-count    { font-size:12px; font-weight:500; padding:1px 8px; border-radius:999px;
                  background:color-mix(in srgb, var(--text) 7%, transparent); color:var(--text-muted); }
  .tab-on .tab-count { background:color-mix(in srgb, var(--accent) 14%, transparent); color:var(--accent); }

  /* toolbar */
  .toolbar      { display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; margin-bottom:20px; }
  .result-range { margin:0; font-size:14px; color:var(--text-muted); }
  .toolbar-right { display:flex; align-items:center; gap:10px; margin-left:auto; }
  .sort         { display:flex; align-items:center; gap:8px; font-size:13px; color:var(--text-muted); }
  /* The native arrow ignores padding and collides with rounded corners — draw our own chevron. */
  .sort-select  { position:relative; display:inline-flex; }
  .sort-select::after { content:''; position:absolute; right:15px; top:50%; width:6px; height:6px; pointer-events:none;
                        border-right:1.5px solid var(--text-muted); border-bottom:1.5px solid var(--text-muted);
                        transform:translateY(-70%) rotate(45deg); }
  .sort select  { -webkit-appearance:none; appearance:none; margin:0; padding:8px 38px 8px 16px;
                  border:1px solid var(--border); border-radius:var(--btn-radius); background:var(--surface);
                  font:inherit; font-size:13px; font-weight:500; line-height:1.3; color:var(--text); cursor:pointer;
                  transition:border-color 0.15s; }
  .sort select:hover { border-color:color-mix(in srgb, var(--text) 30%, var(--surface)); }
  .sort select:focus-visible { outline:none; border-color:var(--accent);
                               box-shadow:0 0 0 3px color-mix(in srgb, var(--accent) 18%, transparent); }
  .hamburger-btn { display:none; align-items:center; gap:6px; padding:7px 14px; border:1.5px solid var(--accent); border-radius:var(--btn-radius);
                   background:var(--surface); color:var(--accent); font-size:13px; font-weight:600; cursor:pointer; }
  .filter-badge  { display:inline-flex; align-items:center; justify-content:center; width:18px; height:18px;
                   border-radius:50%; background:var(--accent); color:var(--on-accent); font-size:10px; font-weight:700; }

  /* grid */
  .grid-area    { flex:1; min-width:0; }
  .product-grid { display:grid; grid-template-columns:repeat(var(--cols-d), 1fr); gap:var(--gap); transition:opacity 0.15s; }
  .is-loading   { opacity:0.5; pointer-events:none; }

  .loading, .empty { padding:80px 20px; text-align:center; color:var(--text-muted); font-size:15px;
                     background:var(--surface); border:1px dashed var(--border); border-radius:var(--radius-card); }
  .link-btn     { background:none; border:none; color:var(--accent); cursor:pointer; text-decoration:underline; font-size:14px; }
  .error        { padding:40px; text-align:center; color:#b91c1c; font-size:14px; background:#fef2f2;
                  border:1px solid #fecaca; border-radius:var(--radius-card); }
  .error p      { margin:0 0 12px; }
  .error button { padding:8px 16px; border:1px solid #fca5a5; border-radius:999px; background:#fff; color:#b91c1c; cursor:pointer; }

  /* pagination */
  .pagination   { display:flex; align-items:center; justify-content:center; flex-wrap:wrap; gap:6px; margin-top:40px; }
  .pagination button { min-width:38px; height:38px; padding:0 12px; border:1px solid var(--border); border-radius:var(--btn-radius);
                       background:var(--surface); cursor:pointer; font-size:13px; font-weight:500; color:var(--text); }
  .pagination button:not(:disabled):hover { border-color:var(--accent); color:var(--accent); }
  .pagination button:disabled { opacity:0.4; cursor:not-allowed; }
  .pagination .page-on, .pagination .page-on:not(:disabled):hover { background:var(--accent); border-color:var(--accent); color:var(--on-accent); font-weight:700; }
  .page-gap     { font-size:13px; color:var(--text-muted); padding:0 2px; }

  /* footer */

  /* drawer */
  .drawer-overlay { position:fixed; inset:0; background:#11182766; backdrop-filter:blur(2px); z-index:350; }
  .drawer         { position:fixed; top:0; bottom:0; right:0; width:320px; max-width:85vw;
                    background:var(--surface); z-index:351; display:flex; flex-direction:column;
                    box-shadow:var(--shadow-pop); transform:translateX(100%); transition:transform 0.25s ease; }
  .drawer-open    { transform:translateX(0); }
  .drawer-header  { display:flex; align-items:center; padding:18px 20px; border-bottom:1px solid var(--border); gap:8px; }
  .drawer-title   { font-size:16px; font-weight:700; flex:1; }
  .drawer-clear   { font-size:12px; color:var(--text-muted); background:none; border:none; cursor:pointer; text-decoration:underline; }
  .drawer-close   { width:32px; height:32px; border:none; background:var(--surface-sunken); color:var(--text); border-radius:50%;
                    cursor:pointer; font-size:14px; display:flex; align-items:center; justify-content:center; }
  .drawer-body    { flex:1; overflow-y:auto; padding:20px; }
  .drawer-footer  { padding:16px 20px; border-top:1px solid var(--border); }
  .drawer-apply   { width:100%; padding:14px; border:none; background:var(--accent); color:var(--on-accent); border-radius:var(--btn-radius);
                    font-size:15px; font-weight:600; cursor:pointer; }

  /* responsive breakpoints */
  @media (max-width:900px) {
    .desktop-only  { display:none; }
    .tablet-only   { display:flex; }
    .product-grid  { grid-template-columns:repeat(var(--cols-t), 1fr); }
    .body-layout   { padding:var(--section-pad) min(var(--side-pad), 24px); }
    .tabs-row      { padding:var(--section-pad) min(var(--side-pad), 24px) 0; }
  }
  @media (max-width:600px) {
    .product-grid  { grid-template-columns:repeat(var(--cols-m), 1fr); }
    .search-hero   { padding:24px 16px; }
    .body-layout   { padding:16px min(var(--side-pad), 16px); }
    .tabs-row      { padding:16px min(var(--side-pad), 16px) 0; }
    .product-grid  { gap:12px; }
    .nav           { padding:12px 16px; gap:12px; }
    .nav-logo      { font-size:16px; }
    .logo-img      { max-height:min(var(--logo-h), 36px); max-width:130px; }
    .hero-image    { padding-top:40px; padding-bottom:36px; }
    .search-btn    { padding:11px 16px; }
  }
</style>
