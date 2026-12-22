<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Page templates: start a page from a built-in or saved template, or save this
  page as a template. Templates are edited on the Templates screen; a page keeps
  its own copy, so editing a template never changes pages made from it.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { config } from '../../lib/stores/builderStore.js';
  import { PAGE_TEMPLATES, type TemplateId } from '../../lib/templates/pageTemplates.js';
  import { applySavedTemplate, applyTemplate, templateErrors } from '../../lib/controller/templateController.js';
  import { libraryErrors, loadTemplates, saveCurrentAsTemplate, savedTemplates } from '../../lib/controller/templateLibrary.js';
  import { editTemplateUrl, type TemplateRecord } from '../../lib/templates/templatePackage.js';

  let open = false;
  let name = '';
  let justSaved: TemplateRecord | null = null;

  onMount(loadTemplates);

  const replacing = () => !!($config.layout || $config.index_id || $config.pipeline_id);
  function use(id: TemplateId) {
    if (replacing() && !confirm('Replace this page\'s sections with the template? It becomes a content page (no search results).')) return;
    if (applyTemplate(id)) open = false;
  }
  function useSaved(t: TemplateRecord) {
    if (replacing() && !confirm(`Replace this page's sections with “${t.name}”?`)) return;
    if (applySavedTemplate(t)) open = false;
  }
  async function save() {
    justSaved = await saveCurrentAsTemplate(name);
    if (justSaved) name = '';
  }
</script>

<div class="divider"></div>
<button class="toggle" aria-expanded={open} on:click={() => (open = !open)}>
  <span class="section-label">Page templates</span><span>{open ? '−' : '+'}</span>
</button>
{#if open}
  <ul class="list">
    {#each $savedTemplates as t (t.id)}
      <li>
        <div><strong>{t.name}</strong><span>{t.package.description || (t.package.kind === 'search' ? 'Search page' : 'Content page')} · yours</span></div>
        <a href={editTemplateUrl(t.id)} target="_blank" rel="noopener" aria-label="Edit the {t.name} template">Edit ↗</a>
        <button on:click={() => useSaved(t)} aria-label="Use the {t.name} template">Use</button>
      </li>
    {/each}
    {#each PAGE_TEMPLATES as t (t.id)}
      <li>
        <div><strong>{t.label}</strong><span>{t.description}</span></div>
        <button on:click={() => use(t.id)} aria-label="Use the {t.label} template">Use</button>
      </li>
    {/each}
  </ul>
  <p class="hint">Sample text shows in the preview only, until you edit it. <a href="/templates" target="_blank" rel="noopener">Manage templates ↗</a></p>
  {#if $templateErrors.length}<ul class="errors" role="alert">{#each $templateErrors as e}<li>{e}</li>{/each}</ul>{/if}

  <div class="row">
    <input type="text" placeholder="Template name" aria-label="Template name" bind:value={name} maxlength="80" />
    <button disabled={!name.trim()} on:click={save}>Save this page as a template</button>
  </div>
  {#if justSaved}<p class="ok" role="status">Saved “{justSaved.name}”. <a href={editTemplateUrl(justSaved.id)} target="_blank" rel="noopener">Edit it ↗</a></p>{/if}
  {#if $libraryErrors.length}<ul class="errors" role="alert">{#each $libraryErrors as e}<li>{e}</li>{/each}</ul>{/if}
{/if}

<style>
  .divider { border: none; border-top: 1px solid #e5e7eb; margin: 0; }
  .toggle  { display: flex; justify-content: space-between; align-items: center; border: none; background: none; padding: 0; cursor: pointer; color: #6b7280; }
  .section-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #6b7280; }
  .list    { display: flex; flex-direction: column; gap: 6px; margin: 0; padding: 0; list-style: none; }
  .list li { display: flex; gap: 8px; align-items: center; padding: 8px; border: 1px solid #e5e7eb; border-radius: 6px; }
  .list div { flex: 1; display: flex; flex-direction: column; gap: 2px; font-size: 12px; min-width: 0; }
  .list span { font-size: 11px; color: #6b7280; }
  .list button { padding: 4px 10px; border: 1px solid #c7d2fe; border-radius: 6px; background: #eef2ff; font-size: 12px; cursor: pointer; }
  .list a, .hint a, .ok a { font-size: 12px; color: #4f46e5; }
  .hint    { margin: 0; font-size: 11px; color: #9ca3af; }
  .row     { display: flex; gap: 6px; }
  .row input { flex: 1; min-width: 0; padding: 5px 8px; border: 1px solid #d1d5db; border-radius: 6px; font-size: 12px; }
  .row button { padding: 5px 10px; border: 1px solid #d1d5db; border-radius: 6px; background: #fff; font-size: 12px; cursor: pointer; }
  .ok      { margin: 0; font-size: 12px; color: #047857; }
  .errors  { margin: 0; padding: 6px 8px 6px 22px; font-size: 12px; color: #991b1b; background: #fef2f2; border-radius: 6px; }
</style>
