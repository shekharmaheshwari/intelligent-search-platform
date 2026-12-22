<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  "New page": its name, its site, and the template it starts from. Opens the builder.
-->
<script lang="ts">
  import { createEventDispatcher, onMount } from 'svelte';
  import { loadTemplates, savedTemplates } from '../../lib/controller/templateLibrary.js';
  import { loadSites, sites } from '../../lib/controller/pageSiteController.js';
  import { newPageUrl, templateChoices } from '../../lib/templates/templateChoices.js';
  import TemplatePicker from './TemplatePicker.svelte';

  /** Preset site (from the Sites screen). */
  export let siteId = '';

  const dispatch = createEventDispatcher<{ close: void }>();
  let title = '';
  let ref = siteId ? 'builtin:about' : '';

  onMount(() => { loadTemplates(); loadSites().catch(() => undefined); });
  $: choices = templateChoices($savedTemplates);
  $: chosen = choices.find(c => c.ref === ref);
  $: siteName = $sites.find(s => s.id === siteId)?.config.name;

  function create() { window.location.href = newPageUrl({ ref, siteId, title }); }
</script>

<div class="backdrop" on:click|self={() => dispatch('close')} role="presentation">
  <form class="dialog" role="dialog" aria-label="New page" on:submit|preventDefault={create}>
    <h2>New page</h2>
    <label>Page name <input bind:value={title} placeholder="e.g. Plant care" maxlength="80" /></label>
    <label>Site
      <select bind:value={siteId}>
        <option value="">None — a page on its own</option>
        {#each $sites as s}<option value={s.id}>{s.config.name}</option>{/each}
      </select>
    </label>
    <span class="label">Start from template</span>
    <TemplatePicker {choices} bind:value={ref} />
    <p class="summary">
      This page will use <strong>{chosen?.name ?? 'Blank search page'}</strong>{siteName ? ` in ${siteName}` : ''}.
      {#if chosen?.kind === 'search'}You'll pick its index or pipeline in the builder.{/if}
    </p>
    <div class="actions">
      <button type="button" class="secondary" on:click={() => dispatch('close')}>Cancel</button>
      <button type="submit" class="primary">Create page</button>
    </div>
  </form>
</div>

<style>
  .backdrop { position: fixed; inset: 0; background: rgba(17, 24, 39, .4); display: grid; place-items: center; z-index: 50; }
  .dialog   { width: min(520px, 92vw); max-height: 90vh; overflow: auto; background: #fff; border-radius: 12px; padding: 20px;
              display: flex; flex-direction: column; gap: 12px; font: 14px system-ui, sans-serif; color: #111827; }
  h2        { margin: 0; font-size: 18px; }
  label, .label { display: flex; flex-direction: column; gap: 4px; font-size: 13px; font-weight: 600; color: #374151; }
  input, select { padding: 7px 9px; border: 1px solid #d1d5db; border-radius: 6px; font: inherit; font-weight: 400; }
  .summary  { margin: 0; font-size: 13px; color: #374151; }
  .actions  { display: flex; justify-content: flex-end; gap: 8px; }
  button    { padding: 8px 16px; border-radius: 7px; font-weight: 600; cursor: pointer; font-size: 13px; }
  .primary  { background: #6366f1; color: #fff; border: none; }
  .secondary { background: #fff; color: #374151; border: 1px solid #d1d5db; }
</style>
