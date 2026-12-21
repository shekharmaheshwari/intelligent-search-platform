<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Page templates: start a content page from Home, About / Visit or Landing.
  Sample text shows in the preview only, until you edit it.
-->
<script lang="ts">
  import { config } from '../../lib/stores/builderStore.js';
  import { PAGE_TEMPLATES, type TemplateId } from '../../lib/templates/pageTemplates.js';
  import { applyTemplate, templateErrors } from '../../lib/controller/templateController.js';

  let open = false;

  function use(id: TemplateId) {
    const replacing = $config.layout || $config.index_id || $config.pipeline_id;
    if (replacing && !confirm('Replace this page\'s sections with the template? It becomes a content page (no search results).')) return;
    if (applyTemplate(id)) open = false;
  }
</script>

<div class="divider"></div>
<button class="toggle" aria-expanded={open} on:click={() => (open = !open)}>
  <span class="section-label">Page templates</span><span>{open ? '−' : '+'}</span>
</button>
{#if open}
  <ul class="list">
    {#each PAGE_TEMPLATES as t (t.id)}
      <li>
        <div><strong>{t.label}</strong><span>{t.description}</span></div>
        <button on:click={() => use(t.id)} aria-label="Use the {t.label} template">Use</button>
      </li>
    {/each}
  </ul>
  <p class="hint">Sample text shows in the preview only, until you edit it.</p>
  {#if $templateErrors.length}<ul class="errors" role="alert">{#each $templateErrors as e}<li>{e}</li>{/each}</ul>{/if}
{/if}

<style>
  .divider { border: none; border-top: 1px solid #e5e7eb; margin: 0; }
  .toggle  { display: flex; justify-content: space-between; align-items: center; border: none; background: none; padding: 0; cursor: pointer; color: #6b7280; }
  .section-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #6b7280; }
  .list    { display: flex; flex-direction: column; gap: 6px; margin: 0; padding: 0; list-style: none; }
  .list li { display: flex; gap: 8px; align-items: center; padding: 8px; border: 1px solid #e5e7eb; border-radius: 6px; }
  .list div { flex: 1; display: flex; flex-direction: column; gap: 2px; font-size: 12px; }
  .list span { font-size: 11px; color: #6b7280; }
  .list button { padding: 4px 10px; border: 1px solid #c7d2fe; border-radius: 6px; background: #eef2ff; font-size: 12px; cursor: pointer; }
  .hint    { margin: 0; font-size: 11px; color: #9ca3af; }
  .errors  { margin: 0; padding: 6px 8px 6px 22px; font-size: 12px; color: #991b1b; background: #fef2f2; border-radius: 6px; }
</style>
