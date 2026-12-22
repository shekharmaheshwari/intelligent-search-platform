<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The page's kind (search or content) and site (docs/style.md §6). In a site the
  page uses the site's look and shared sections; it can hide a shared section.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { config } from '../../lib/stores/builderStore.js';
  import { loadSites, setPageKind, setPageSite, sites, toggleHiddenShared } from '../../lib/controller/pageSiteController.js';
  import { typeLabel } from '../../lib/layout/fields.js';
  import OptionButtons from './OptionButtons.svelte';
  import PageLook from './PageLook.svelte';
  import PageTemplateLink from './PageTemplateLink.svelte';

  const KINDS: { value: 'search' | 'content'; label: string }[] = [
    { value: 'search', label: 'Search page' }, { value: 'content', label: 'Content page' },
  ];

  onMount(loadSites);

  $: kind = $config.kind ?? 'search';
  $: site = $sites.find(s => s.id === $config.site_id);
  $: hidden = new Set($config.hidden_shared ?? []);
</script>

<!-- Back from the Sites screen: show what was changed there. -->
<svelte:window on:focus={loadSites} />

<div class="divider"></div>
<span class="section-label">Page & site</span>

<div class="field-group">
  <OptionButtons options={KINDS} value={kind} on:change={e => setPageKind(e.detail)} />
  {#if kind === 'content'}<span class="hint">No results or index; add products with product rails.</span>{/if}
</div>

<div class="sub-field">
  <span>Site</span>
  <select aria-label="Site" value={$config.site_id ?? ''} on:change={e => setPageSite(e.currentTarget.value)}>
    <option value="">None (stand-alone)</option>
    {#each $sites as s}<option value={s.id}>{s.config.name}</option>{/each}
  </select>
</div>

<PageLook {site} />
<PageTemplateLink />
{#if site}
  <span class="hint">Shared with every page in the site:</span>
  {#each site.config.shared as s (s.role)}
    <label class="check">
      <input type="checkbox" checked={!hidden.has(s.role)} on:change={e => toggleHiddenShared(s.role, !e.currentTarget.checked)} />
      {typeLabel(s.type)}
    </label>
  {/each}
  <a class="link" href="/sites?site={site.id}" target="_blank" rel="noopener">Edit site</a>
{:else}
  <a class="link" href="/sites">Manage sites</a>
{/if}

<style>
  .divider       { border: none; border-top: 1px solid #e5e7eb; margin: 0; }
  .section-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #6b7280; }
  .field-group   { display: flex; flex-direction: column; gap: 6px; }
  .hint          { font-size: 11px; color: #9ca3af; }
  .sub-field     { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; color: #374151; }
  .sub-field select { max-width: 60%; padding: 5px 8px; border: 1px solid #d1d5db; border-radius: 6px; font-size: 12px; }
  .check         { display: flex; align-items: center; gap: 6px; font-size: 12px; color: #374151; }
  .link          { font-size: 12px; color: #6366f1; }
</style>
