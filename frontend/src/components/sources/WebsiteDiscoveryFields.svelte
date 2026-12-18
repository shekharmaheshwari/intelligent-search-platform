<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Website connector: how to find pages (sitemap, follow links from a parent URL,
  or a single page) and the URL for that choice. Used by the create wizard and
  the connector settings tab; see WebsiteDiscoveryFields.helpers.ts.
-->
<script lang="ts">
  import { DISCOVERY_OPTIONS, discoveryOption, type DiscoveryMode } from './WebsiteDiscoveryFields.helpers';

  export let discovery: DiscoveryMode = 'sitemap';
  export let url = '';
  export let maxDepth = 5;

  $: option = discoveryOption(discovery);
</script>

<div class="discovery">
  <span class="label">Find pages from</span>
  <div class="modes" role="radiogroup" aria-label="Find pages from">
    {#each DISCOVERY_OPTIONS as o}
      <label class="mode" class:sel={discovery === o.mode}>
        <input type="radio" name="discovery" value={o.mode} bind:group={discovery} />
        {o.label}
      </label>
    {/each}
  </div>
  <p class="help">{option.help}</p>

  <label class="field">{option.urlLabel}
    <input bind:value={url} placeholder={option.placeholder} />
  </label>

  {#if discovery === 'links'}
    <label class="field">Link depth <span class="hint">(how many links away from the start URL, 0–20, default 5)</span>
      <input type="number" bind:value={maxDepth} min="0" max="20" />
    </label>
  {/if}
</div>

<style>
  .discovery { display: flex; flex-direction: column; gap: 8px; }
  .label     { font-size: 12px; color: var(--text-4); }
  .modes     { display: flex; gap: 6px; flex-wrap: wrap; }
  .mode      { display: flex; align-items: center; gap: 6px; padding: 6px 10px; font-size: 12px;
               border: 1px solid var(--border); border-radius: 6px; cursor: pointer; color: var(--text-3); }
  .mode.sel  { border-color: var(--accent); color: var(--text-2); }
  .mode input { margin: 0; }
  .help      { margin: 0; font-size: 11px; color: var(--text-5); line-height: 1.5; }
  .field     { display: flex; flex-direction: column; gap: 5px; font-size: 12px; color: var(--text-4); }
  .field input { background: var(--bg-3); border: 1px solid var(--border); border-radius: 6px;
                 padding: 7px 10px; color: var(--text-2); font-size: 12px; font-family: inherit; }
  .field input:focus { outline: none; border-color: var(--accent); }
  .hint      { font-size: 10px; color: var(--text-5); }
</style>
