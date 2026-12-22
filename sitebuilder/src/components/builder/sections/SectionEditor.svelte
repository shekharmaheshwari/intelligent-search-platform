<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Body of one section in the Sections panel: style (variant), content and
  settings fields. Used for top-level sections and for sections inside columns.
-->
<script lang="ts">
  import { patchContent, patchSettings, setVariant } from '../../../lib/controller/layoutController.js';
  import { editingTemplate } from '../../../lib/controller/templateEditController.js';
  import { useSample } from '../../../lib/controller/sampleController.js';
  import { LAYOUT_RULES, type Section } from '../../../lib/layout/schema.js';
  import { SECTION_FIELDS, fieldsFor } from '../../../lib/layout/fields.js';
  import SectionField from './SectionField.svelte';

  export let section: Section;

  $: spec = LAYOUT_RULES.types[section.type];
  $: fields = SECTION_FIELDS[section.type];
</script>

{#if section.placeholder && !$editingTemplate}
  <div class="sample">Shoppers won’t see this sample text until you edit it.
    <button on:click={() => useSample(section.id)}>Use this text</button></div>
{/if}
{#if spec.variants.length > 1}
  <label class="sub">Style
    <select value={section.style.variant} on:change={e => setVariant(section.id, e.currentTarget.value)}>
      {#each spec.variants as v}<option value={v}>{v.replace(/-/g, ' ')}</option>{/each}
    </select>
  </label>
{/if}
<slot />
{#if fields}
  {#each fieldsFor(fields.content, section.style.variant) as f (f.key)}
    <SectionField spec={f} value={section.content[f.key]} on:change={e => patchContent(section.id, { [f.key]: e.detail })} />
  {/each}
  {#each fieldsFor(fields.settings, section.style.variant) as f (f.key)}
    <SectionField spec={f} value={section.style.settings[f.key]} on:change={e => patchSettings(section.id, { [f.key]: e.detail })} />
  {/each}
{:else}
  <p class="hint">This section has no settings yet.</p>
{/if}

<style>
  .sub    { display: flex; align-items: center; justify-content: space-between; font-size: 12px; color: #374151; }
  select  { padding: 4px 6px; border: 1px solid #d1d5db; border-radius: 6px; font-size: 12px; }
  .sample { display: flex; align-items: center; gap: 8px; padding: 6px 8px; border-radius: 6px; background: #fffbeb; color: #92400e; font-size: 12px; }
  .sample button { flex: none; padding: 3px 8px; border: 1px solid #d97706; border-radius: 6px; background: #fff; color: #92400e; font: inherit; font-weight: 600; cursor: pointer; }
  .hint   { margin: 0; font-size: 11px; color: #9ca3af; }
</style>
