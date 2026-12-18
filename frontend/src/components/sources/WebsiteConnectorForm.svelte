<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The website connector form (sitemap, follow links from a parent URL, or a
  single page), shared by the create wizard and the Rebuild dialog. The parent
  owns the state; see WebsiteConnectorForm.helpers.ts for initWebsiteForm /
  validateWebsiteForm / buildWebsiteConfig.

  Usage:
    let website = initWebsiteForm(savedConnector);
    <WebsiteConnectorForm bind:state={website} showWorkers />
-->
<script lang="ts">
  import WebsiteDiscoveryFields from './WebsiteDiscoveryFields.svelte';
  import type { WebsiteFormState } from './WebsiteConnectorForm.helpers';

  export let state: WebsiteFormState;
  /** Show the parallel-crawl settings (pages per worker, max workers). */
  export let showWorkers = false;

  const addInclude    = () => state.includePatterns = [...state.includePatterns, { value: '' }];
  const removeInclude = (i: number) => state.includePatterns = state.includePatterns.filter((_, x) => x !== i);
  const addExclude    = () => state.excludePatterns = [...state.excludePatterns, { value: '' }];
  const removeExclude = (i: number) => state.excludePatterns = state.excludePatterns.filter((_, x) => x !== i);
  const addMeta       = () => state.metaFields = [...state.metaFields, { key: '', value: '' }];
  const removeMeta    = (i: number) => state.metaFields = state.metaFields.filter((_, x) => x !== i);
</script>

<div class="website-form">
  <WebsiteDiscoveryFields bind:discovery={state.discovery} bind:url={state.url} bind:maxDepth={state.maxDepth} />

  <div class="row">
    <label class="field">Max pages <span class="hint">(default 50)</span>
      <input type="number" bind:value={state.maxPages} min="1" max="200000" />
    </label>
    <label class="field">Content selector <span class="hint">(optional)</span>
      <input bind:value={state.selector} placeholder="article, .post-content" />
    </label>
  </div>

  {#if showWorkers}
    <div class="row">
      <label class="field">Pages per worker <span class="hint">(default 1000)</span>
        <input type="number" bind:value={state.pagesPerWorker} min="1" max="200000" />
      </label>
      <label class="field">Max parallel workers <span class="hint">(default 8, max 32)</span>
        <input type="number" bind:value={state.maxWorkers} min="1" max="32" />
      </label>
    </div>
  {/if}

  <label class="field">User Agent <span class="hint">(optional — for sites that block crawlers)</span>
    <input bind:value={state.userAgent} placeholder="Mozilla/5.0 (compatible; MyBot/1.0)" />
  </label>

  <div class="field">
    <span>Include patterns <span class="hint">(optional — URL must contain at least one)</span></span>
    {#each state.includePatterns as row, i}
      <div class="item">
        <input bind:value={row.value} placeholder="/support/" aria-label="Include pattern" />
        <button class="rm" type="button" aria-label="Remove" on:click={() => removeInclude(i)}>✕</button>
      </div>
    {/each}
    <button type="button" class="add" on:click={addInclude}>+ Add include pattern</button>
  </div>

  <div class="field">
    <span>Exclude patterns <span class="hint">(optional — URL must not contain any)</span></span>
    {#each state.excludePatterns as row, i}
      <div class="item">
        <input bind:value={row.value} placeholder="/tag/" aria-label="Exclude pattern" />
        <button class="rm" type="button" aria-label="Remove" on:click={() => removeExclude(i)}>✕</button>
      </div>
    {/each}
    <button type="button" class="add" on:click={addExclude}>+ Add exclude pattern</button>
  </div>

  <div class="field">
    <span>Meta field mappings <span class="hint">(optional — map meta tags to filterable fields)</span></span>
    {#each state.metaFields as row, i}
      <div class="item">
        <input bind:value={row.key} placeholder="og:site_name" aria-label="Meta tag" />
        <span class="arrow">→</span>
        <input bind:value={row.value} placeholder="site_name" aria-label="ISP field" />
        <button class="rm" type="button" aria-label="Remove" on:click={() => removeMeta(i)}>✕</button>
      </div>
    {/each}
    <button type="button" class="add" on:click={addMeta}>+ Add field</button>
  </div>
</div>

<style>
  .website-form { display: flex; flex-direction: column; gap: 11px; }
  .row   { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .field { display: flex; flex-direction: column; gap: 5px; font-size: 12px; color: var(--text-4); }
  .hint  { font-size: 10px; color: var(--text-5); font-weight: 400; }
  input  { background: var(--bg-3); border: 1px solid var(--border); border-radius: 6px;
           padding: 7px 10px; color: var(--text-2); font-size: 12px; font-family: inherit; min-width: 0; }
  input:focus { outline: none; border-color: var(--accent); }
  .item  { display: flex; align-items: center; gap: 6px; }
  .item input { flex: 1; }
  .arrow { color: var(--text-5); }
  .rm    { background: none; border: 1px solid var(--border-3); border-radius: 5px; color: var(--text-5);
           font-size: 11px; padding: 4px 7px; cursor: pointer; flex-shrink: 0; }
  .rm:hover { border-color: var(--danger-border); color: var(--danger-text); }
  .add   { background: none; border: 1px dashed var(--border-3); border-radius: 5px; color: var(--text-5);
           font-size: 11px; padding: 5px 12px; cursor: pointer; }
  .add:hover { border-color: var(--accent); color: var(--accent); }
</style>
