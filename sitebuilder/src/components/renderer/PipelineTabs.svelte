<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  Pipeline tabs (one per source, plus All): a full-width row above the aside and
  main regions, so switching tabs never moves them.
-->
<script lang="ts">
  import { setTab } from '../../lib/controller/searchController.js';
  import { activeTab, loading, tabs } from '../../lib/stores/searchStore.js';
</script>

<div class="tabs-row">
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

<style>
  .tabs-row     { width:100%; max-width:var(--content-max); margin:0 auto; padding:var(--section-pad) var(--side-pad) 0; box-sizing:border-box; }
  .result-tabs  { display:flex; gap:4px; border-bottom:1px solid var(--border); overflow-x:auto; scrollbar-width:none; }
  .result-tab   { flex-shrink:0; display:inline-flex; align-items:center; gap:8px; padding:10px 16px; margin-bottom:-1px;
                  background:none; border:none; border-bottom:2px solid transparent; font:inherit; font-size:14px; font-weight:500;
                  color:var(--text-muted); cursor:pointer; white-space:nowrap; }
  .result-tab:hover:not(:disabled) { color:var(--text); }
  .result-tab.tab-on { color:var(--accent); border-bottom-color:var(--accent); font-weight:600; }
  .result-tab:disabled { cursor:default; opacity:0.6; }
  .tab-count    { font-size:12px; font-weight:500; padding:1px 8px; border-radius:999px;
                  background:color-mix(in srgb, var(--text) 7%, transparent); color:var(--text-muted); }
  .tab-on .tab-count { background:color-mix(in srgb, var(--accent) 14%, transparent); color:var(--accent); }

  @media (max-width:900px) {
    .tabs-row      { padding:var(--section-pad) min(var(--side-pad), 24px) 0; }
  }
  @media (max-width:600px) {
    .tabs-row      { padding:16px min(var(--side-pad), 16px) 0; }
  }
</style>
