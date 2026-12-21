<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import type { Section } from '../../lib/layout/schema.js';
  import type { PageConfig, SortKey } from '../../lib/types.js';
  import GenericProductCard from '../renderer/GenericProductCard.svelte';
  import AIOverview from '../renderer/AIOverview.svelte';
  import { clearFilters, goToPage, load, overviewIndex, recordClick, setSort } from '../../lib/controller/searchController.js';
  import {
    activeTab, error, imageQuery, items, loading, page, query, quickViewItem, sort, total, totalPages,
  } from '../../lib/stores/searchStore.js';
  import { drawerOpen } from '../../lib/stores/searchBoxStore.js';
  import { pageView } from '../../lib/stores/pageViewStore.js';
  import { recordView } from '../../lib/services/actionHistoryService.js';

  export let section: Section;
  $: void section;

  $: v = $pageView!;
  $: overviewFor = overviewIndex($activeTab);
  $: from = $total === 0 ? 0 : ($page - 1) * v.perPage + 1;
  $: to = Math.min($page * v.perPage, $total);
  $: pageItems = buildPages($page, $totalPages);

  function onSortChange(e: Event) {
    setSort((e.currentTarget as HTMLSelectElement).value as SortKey);
  }

  function onCardClick(e: CustomEvent<{ item: Record<string, any>; rank: number }>) {
    const { item, rank } = e.detail;
    recordClick(item, rank);
    recordView(item, v.card);
    if (v.feat.quick_view) quickViewItem.set(item);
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

{#if v}
  <div class="toolbar isp-results__toolbar">
    <p class="result-range">
      {#if $loading}Searching…
      {:else if $total > 0}
        Showing {from}–{to} of {$total}{#if $imageQuery}{' '}visually similar{/if}{#if $query}{' '}for “{$query}”{/if}
      {/if}
    </p>
    <div class="toolbar-right">
      {#if v.showSidebar}
        <button class="hamburger-btn tablet-only" on:click={() => drawerOpen.set(true)}>
          ☰ Filters
          {#if v.activeFilterCount > 0}<span class="filter-badge">{v.activeFilterCount}</span>{/if}
        </button>
      {/if}
      {#if v.feat.sort && !v.sortInBar}
        <label class="sort">
          <span>Sort</span>
          <span class="sort-select">
            <select value={$sort} on:change={onSortChange}>
              {#each v.sorts as s}<option value={s.key}>{s.label}</option>{/each}
            </select>
          </span>
        </label>
      {/if}
    </div>
  </div>

  {#if v.feat.ai_overview && !$error && overviewFor}
    {#key overviewFor}
      <AIOverview indexId={overviewFor} accent={v.accent} quickView={v.feat.quick_view} />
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
      {#if v.activeFilterCount > 0}<button class="link-btn" on:click={clearFilters}>Clear filters</button>{/if}
    </div>
  {:else}
    <div class="product-grid isp-results" class:is-loading={$loading} style={colsCss(v.cfg.grid)}>
      {#each $items as item, i (`${item.__source ?? ''}:${item.id ?? i}`)}
        <GenericProductCard
          {item}
          card={v.card}
          accent={v.accent}
          quickView={v.feat.quick_view}
          layout={v.cfg.theme.card_layout}
          rank={($page - 1) * v.perPage + i}
          on:cardclick={onCardClick}
        />
      {/each}
    </div>
    {#if pageItems.length}
      <nav class="pagination isp-pagination" aria-label="Pagination">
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
{/if}

<style>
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

  @media (max-width:900px) {
    .tablet-only   { display:flex; }
    .product-grid  { grid-template-columns:repeat(var(--cols-t), 1fr); }
  }
  @media (max-width:600px) {
    .product-grid  { grid-template-columns:repeat(var(--cols-m), 1fr); }
    .product-grid  { gap:12px; }
  }
</style>
