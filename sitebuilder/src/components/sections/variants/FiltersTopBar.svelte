<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Filters, variant "top-bar": a row above the results with one dropdown per
  filter. settings: show_count (product count in the bar), sort_in_bar (the
  sort menu moves here from the results toolbar). Below 900px the results
  toolbar's Filters button opens the drawer instead.
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import type { SortKey } from '../../../lib/types.js';
  import FacetList from '../../renderer/FacetList.svelte';
  import { clearFilters, setSort } from '../../../lib/controller/searchController.js';
  import { activeFilters, loading, priceBands, sort, total } from '../../../lib/stores/searchStore.js';
  import { pageView } from '../../../lib/stores/pageViewStore.js';

  export let section: Section;

  const PRICE = '__price';

  let open: string | null = null;
  let bar: HTMLElement;

  $: v = $pageView;
  $: showCount = section.style.settings.show_count === true;
  $: groups = v ? [...(v.showPrice ? [PRICE] : []), ...v.facetFields] : [];
  $: selected = (g: string) => (g === PRICE ? $priceBands.length : ($activeFilters[g] ?? []).length);

  function label(f: string) {
    return f === PRICE ? 'Price' : f.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
  }
  function onSort(e: Event) { setSort((e.currentTarget as HTMLSelectElement).value as SortKey); }
  function toggle(g: string) { open = open === g ? null : g; }
  function onWindowClick(e: MouseEvent) {
    if (open && bar && !bar.contains(e.target as Node)) open = null;
  }
  function onKeydown(e: KeyboardEvent) {
    if (e.key === 'Escape' && open) {
      const g = open; open = null;
      bar?.querySelector<HTMLButtonElement>(`[data-group="${g}"]`)?.focus();
    }
  }
</script>

<svelte:window on:click={onWindowClick} on:keydown={onKeydown} />

{#if v && (v.showSidebar || v.sortInBar)}
  <div class="bar desktop-only isp-filters isp-filters--top-bar" bind:this={bar}>
    <div class="groups">
      {#each groups as g (g)}
        <div class="group">
          <button type="button" class="trigger isp-filters__item" data-group={g} class:active={selected(g) > 0}
                  aria-expanded={open === g} aria-controls="isp-filter-{g}" on:click|stopPropagation={() => toggle(g)}>
            {label(g)}{#if selected(g)}<span class="n">{selected(g)}</span>{/if}
            <span class="chev" aria-hidden="true"></span>
          </button>
          {#if open === g}
            <div class="panel" id="isp-filter-{g}">
              <FacetList fields={g === PRICE ? [] : [g]} showPrice={g === PRICE} />
            </div>
          {/if}
        </div>
      {/each}
      {#if v.activeFilterCount > 0}
        <button type="button" class="clear" on:click={clearFilters}>Clear all</button>
      {/if}
    </div>
    <div class="end">
      {#if showCount}
        <span class="count isp-filters__count">{$loading && !$total ? '…' : `${$total.toLocaleString('en-US')} products`}</span>
      {/if}
      {#if v.sortInBar && v.feat.sort}
        <label class="sort isp-filters__sort">
          <span>Sort</span>
          <select value={$sort} on:change={onSort}>
            {#each v.sorts as s}<option value={s.key}>{s.label}</option>{/each}
          </select>
        </label>
      {/if}
    </div>
  </div>
{/if}

<style>
  .bar      { position:relative; z-index:30; display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap;
              margin-bottom:20px; padding:10px 12px; background:var(--filter-bar-bg, var(--surface));
              border:1px solid var(--border); border-radius:var(--radius-card); }
  .groups   { display:flex; flex-wrap:wrap; align-items:center; gap:8px; }
  .group    { position:relative; }
  .trigger  { display:inline-flex; align-items:center; gap:8px; padding:8px 14px; border:1px solid var(--border);
              border-radius:var(--btn-radius); background:var(--surface); color:var(--text); font:inherit; font-size:13px;
              font-weight:500; cursor:pointer; }
  .trigger:hover, .trigger[aria-expanded="true"] { border-color:color-mix(in srgb, var(--text) 35%, var(--surface)); }
  .trigger.active { border-color:var(--accent); }
  .n        { display:inline-flex; align-items:center; justify-content:center; min-width:18px; height:18px; padding:0 5px;
              border-radius:999px; background:var(--accent); color:var(--on-accent); font-size:10px; font-weight:700; }
  .chev     { width:6px; height:6px; border-right:1.5px solid currentColor; border-bottom:1.5px solid currentColor;
              transform:translateY(-2px) rotate(45deg); opacity:0.6; }
  .panel    { position:absolute; top:calc(100% + 6px); left:0; min-width:240px; max-height:360px; overflow:auto; padding:16px;
              background:var(--surface); border:1px solid var(--border); border-radius:var(--radius-card); box-shadow:var(--shadow-pop); }
  .clear    { padding:0 4px; border:none; background:none; color:var(--text-muted); font:inherit; font-size:12px;
              text-decoration:underline; cursor:pointer; }
  .end      { display:flex; align-items:center; gap:14px; margin-left:auto; }
  .count    { font-size:13px; color:var(--text-muted); }
  .sort     { display:flex; align-items:center; gap:8px; font-size:13px; color:var(--text-muted); }
  .sort select { padding:7px 12px; border:1px solid var(--border); border-radius:var(--btn-radius); background:var(--surface);
                 color:var(--text); font:inherit; font-size:13px; }

  @media (max-width:900px) {
    .desktop-only { display:none; }
  }
</style>
