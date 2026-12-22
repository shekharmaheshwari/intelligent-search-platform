<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Templates: your saved templates (edit, delete) and the built-in ones (copy to
  make your own). Templates are edited in the builder, like a page.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { PAGE_TEMPLATES } from '../../lib/templates/pageTemplates.js';
  import { editTemplateUrl, type TemplateRecord } from '../../lib/templates/templatePackage.js';
  import { copyBuiltin, libraryErrors, loadTemplates, newTemplate, removeTemplate, savedTemplates } from '../../lib/controller/templateLibrary.js';

  let loading = true;
  onMount(async () => { await loadTemplates(); loading = false; });

  const open = (rec: TemplateRecord | null) => { if (rec) window.location.href = editTemplateUrl(rec.id); };
  async function create() {
    const name = prompt('Name of the new template', 'My template')?.trim();
    if (name) open(await newTemplate(name));
  }
  const kindLabel = (t: TemplateRecord) => (t.package.kind === 'search' ? 'Search page' : 'Content page');
</script>

<div class="console">
  <header>
    <a class="back" href="/console">← Pages</a>
    <a class="back" href="/sites">Sites</a>
    <h1>Templates</h1>
    <button class="primary" on:click={create}>+ New template</button>
  </header>
  <p class="intro">A template is the sections a new page starts with. Use one from a page's settings, under Page templates.
    Pages keep their own copy, so editing a template doesn't change pages already made from it.</p>
  {#if $libraryErrors.length}<ul class="errors" role="alert">{#each $libraryErrors as e}<li>{e}</li>{/each}</ul>{/if}

  <h2>Your templates</h2>
  <ul class="list">
    {#each $savedTemplates as t (t.id)}
      <li>
        <div><strong>{t.name}</strong><span>{t.package.description || kindLabel(t)} · {t.package.layout.sections.length} sections</span></div>
        <a class="btn" href={editTemplateUrl(t.id)}>Edit</a>
        <button class="del" aria-label="Delete {t.name}"
                on:click={() => confirm(`Delete the “${t.name}” template? Pages made from it are kept.`) && removeTemplate(t.id)}>🗑</button>
      </li>
    {:else}
      <li class="empty">{loading ? 'Loading…' : 'None yet. Copy a built-in template, start a new one, or save a page as a template from its settings.'}</li>
    {/each}
  </ul>

  <h2>Built in</h2>
  <ul class="list">
    {#each PAGE_TEMPLATES as t (t.id)}
      <li>
        <div><strong>{t.label}</strong><span>{t.description}</span></div>
        <button class="btn" on:click={async () => open(await copyBuiltin(t.id))} aria-label="Copy {t.label} to edit">Copy to edit</button>
      </li>
    {/each}
  </ul>
</div>

<style>
  .console { max-width: 860px; margin: 0 auto; padding: 24px; font-size: 14px; color: #111827; }
  header   { display: flex; align-items: center; gap: 16px; margin-bottom: 12px; }
  h1       { flex: 1; font-size: 20px; }
  h2       { margin: 24px 0 8px; font-size: 13px; text-transform: uppercase; letter-spacing: 0.05em; color: #6b7280; }
  .back    { color: #6366f1; text-decoration: none; }
  .intro   { color: #4b5563; line-height: 1.5; }
  .list    { list-style: none; display: flex; flex-direction: column; gap: 6px; }
  .list li { display: flex; align-items: center; gap: 12px; padding: 10px 12px; border: 1px solid #e5e7eb; border-radius: 8px; background: #fff; }
  .list div { flex: 1; display: flex; flex-direction: column; gap: 2px; }
  .list span { font-size: 12px; color: #6b7280; }
  .list .empty { color: #6b7280; }
  .btn     { padding: 6px 12px; border: 1px solid #c7d2fe; border-radius: 6px; background: #eef2ff; color: #3730a3; font: inherit; text-decoration: none; cursor: pointer; }
  .del     { border: none; background: none; cursor: pointer; }
  .primary { padding: 8px 16px; border: none; border-radius: 6px; background: #6366f1; color: #fff; font: inherit; font-weight: 600; cursor: pointer; }
  .errors  { padding: 8px 8px 8px 24px; background: #fef2f2; color: #991b1b; border-radius: 6px; font-size: 12px; }
</style>
