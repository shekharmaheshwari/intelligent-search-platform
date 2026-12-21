<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  Filter drawer below the desktop breakpoint, opened from the results toolbar.
-->
<script lang="ts">
  import FacetList from './FacetList.svelte';
  import { clearFilters } from '../../lib/controller/searchController.js';
  import { total } from '../../lib/stores/searchStore.js';
  import { drawerOpen } from '../../lib/stores/searchBoxStore.js';
  import { pageView } from '../../lib/stores/pageViewStore.js';
</script>

{#if $drawerOpen && $pageView}
  <div class="drawer-overlay" on:click={() => drawerOpen.set(false)} role="presentation"></div>
  <div class="drawer drawer-open">
    <div class="drawer-header">
      <span class="drawer-title">Filters</span>
      {#if $pageView.activeFilterCount > 0}
        <button class="drawer-clear" on:click={clearFilters}>Clear all</button>
      {/if}
      <button class="drawer-close" on:click={() => drawerOpen.set(false)} aria-label="Close filters">✕</button>
    </div>
    <div class="drawer-body">
      <FacetList fields={$pageView.facetFields} showPrice={$pageView.showPrice} />
    </div>
    <div class="drawer-footer">
      <button class="drawer-apply" on:click={() => drawerOpen.set(false)}>
        Show {$total} results
      </button>
    </div>
  </div>
{/if}

<style>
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
</style>
