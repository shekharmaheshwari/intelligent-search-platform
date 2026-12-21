<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import type { Section } from '../../lib/layout/schema.js';
  import FacetList from '../renderer/FacetList.svelte';
  import { clearFilters } from '../../lib/controller/searchController.js';
  import { loading } from '../../lib/stores/searchStore.js';
  import { pageView } from '../../lib/stores/pageViewStore.js';

  export let section: Section;
  $: void section;
</script>

{#if $pageView?.showSidebar}
  <aside class="sidebar desktop-only isp-filters" data-variant={section.style.variant}>
    {#if $pageView.activeFilterCount > 0}
      <button class="sidebar-clear" on:click={clearFilters}>Clear all filters ({$pageView.activeFilterCount})</button>
    {/if}
    <FacetList fields={$pageView.facetFields} showPrice={$pageView.showPrice} />
    {#if !$pageView.anyFacetValues && !$loading}
      <p class="sidebar-empty">No filters for this tab.</p>
    {/if}
  </aside>
{/if}

<style>
  .sidebar      { width:240px; flex-shrink:0; align-self:flex-start; position:sticky; top:84px;
                  max-height:calc(100vh - 104px); overflow-y:auto; padding:20px;
                  background:var(--surface); border:1px solid var(--border); border-radius:var(--radius-card); box-sizing:border-box; }
  .sidebar-clear { width:100%; margin-bottom:16px; padding:8px 10px; border:1px solid var(--border); border-radius:var(--radius);
                   background:var(--surface); font-size:12px; font-weight:500; color:var(--text); cursor:pointer; }
  .sidebar-clear:hover { border-color:var(--accent); color:var(--accent); }
  .sidebar-empty { margin:0; font-size:13px; color:var(--text-muted); }

  @media (max-width:900px) {
    .desktop-only  { display:none; }
  }
</style>
