<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Filters, variant "drawer": filters stay in the slide-out drawer at every
  width; on desktop this button opens it (below 900px the results toolbar's
  Filters button does). Placed in main, above the results.
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import { drawerOpen } from '../../../lib/stores/searchBoxStore.js';
  import { pageView } from '../../../lib/stores/pageViewStore.js';

  export let section: Section;
  $: void section;
</script>

{#if $pageView?.showSidebar}
  <div class="row desktop-only isp-filters isp-filters--drawer">
    <button type="button" class="open isp-filters__item" aria-haspopup="dialog" on:click={() => drawerOpen.set(true)}>
      <span aria-hidden="true">☰</span> Filters
      {#if $pageView.activeFilterCount > 0}<span class="n">{$pageView.activeFilterCount}</span>{/if}
    </button>
  </div>
{/if}

<style>
  .row  { margin-bottom:16px; }
  .open { display:inline-flex; align-items:center; gap:8px; padding:8px 16px; border:1.5px solid var(--accent);
          border-radius:var(--btn-radius); background:var(--surface); color:var(--accent); font:inherit; font-size:13px;
          font-weight:600; cursor:pointer; }
  .n    { display:inline-flex; align-items:center; justify-content:center; min-width:18px; height:18px; padding:0 5px;
          border-radius:999px; background:var(--accent); color:var(--on-accent); font-size:10px; font-weight:700; }
  @media (max-width:900px) {
    .desktop-only { display:none; }
  }
</style>
