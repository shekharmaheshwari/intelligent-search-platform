<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import { facets, activeFilters, priceBands, PRICE_BANDS } from '../../lib/stores/searchStore.js';
  import { toggleFilter, togglePriceBand } from '../../lib/controller/searchController.js';

  /** Facet fields to render, in order. */
  export let fields: string[] = [];
  export let showPrice = false;

  const INIT_SHOW = 6;
  let expanded: Record<string, boolean> = {};

  function label(f: string) {
    return f.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
  }
</script>

{#if showPrice}
  <div class="facet-group isp-facets__group">
    <h4 class="facet-title isp-facets__title">Price</h4>
    {#each PRICE_BANDS as band}
      <label class="facet-opt isp-facets__item">
        <input type="checkbox" checked={$priceBands.includes(band.key)} on:change={() => togglePriceBand(band.key)} />
        {band.label}
      </label>
    {/each}
  </div>
{/if}

{#each fields as field}
  {@const opts = $facets[field] ?? []}
  {#if opts.length}
    {@const selected = $activeFilters[field] ?? []}
    <div class="facet-group isp-facets__group">
      <h4 class="facet-title isp-facets__title">{label(field)}</h4>
      {#each (expanded[field] ? opts : opts.slice(0, INIT_SHOW)) as opt}
        <label class="facet-opt isp-facets__item" class:facet-empty={opt.count === 0 && !selected.includes(opt.value)}>
          <input type="checkbox"
                 checked={selected.includes(opt.value)}
                 on:change={() => toggleFilter(field, opt.value)} />
          <span class="facet-val">{opt.value}</span>
          {#if opt.count != null}<span class="facet-count">({opt.count})</span>{/if}
        </label>
      {/each}
      {#if opts.length > INIT_SHOW}
        <button class="facet-more" on:click={() => (expanded = { ...expanded, [field]: !expanded[field] })}>
          {expanded[field] ? 'Show less' : `Show ${opts.length - INIT_SHOW} more`}
        </button>
      {/if}
    </div>
  {/if}
{/each}

<style>
  .facet-group  { margin-bottom:20px; }
  .facet-title  { font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:0.06em;
                  color:var(--text-muted, #6b7280); margin:0 0 8px; }
  .facet-opt    { display:flex; align-items:center; gap:7px; font-size:13px; color:var(--text, #374151);
                  cursor:pointer; padding:3px 0; }
  .facet-opt input { accent-color:var(--accent); }
  .facet-val    { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  .facet-empty  { opacity:0.5; }
  .facet-count  { color:var(--text-muted, #9ca3af); font-size:11px; flex:none; }
  .facet-more   { background:none; border:none; padding:4px 0; font-size:12px; color:var(--text-muted, #6b7280);
                  cursor:pointer; text-decoration:underline; }
</style>
