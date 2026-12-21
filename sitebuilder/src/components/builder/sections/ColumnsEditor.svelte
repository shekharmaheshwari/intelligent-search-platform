<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The columns of a `columns` section: add or remove columns, and the sections
  inside each (add, order, show, edit, remove). See columnsController.ts.
-->
<script lang="ts">
  import { setVisible } from '../../../lib/controller/layoutController.js';
  import { addChild, addColumn, columnTypes, moveChild, removeChild, removeColumn } from '../../../lib/controller/columnsController.js';
  import { LAYOUT_RULES, type Section, type SectionType } from '../../../lib/layout/schema.js';
  import { typeLabel } from '../../../lib/layout/fields.js';
  import SectionEditor from './SectionEditor.svelte';
  import SampleTag from './SampleTag.svelte';
  import { selectedSection } from '../../../lib/stores/sectionFocusStore.js';

  export let section: Section;

  $: open = section.children?.flat().find(c => c.id === $selectedSection)?.id ?? null;
  let adding: number | null = null;
  const types = columnTypes();

  $: cols = section.children ?? [];
  function add(column: number, type: SectionType) {
    const id = addChild(section.id, column, type);
    adding = null;
    if (id) selectedSection.set(id);
  }
</script>

<div class="columns">
  {#each cols as col, c}
    <div class="column" data-column={c + 1}>
      <div class="head">
        <span>Column {c + 1}</span>
        <button class="link" aria-expanded={adding === c} on:click={() => (adding = adding === c ? null : c)}>+ Add</button>
      </div>
      {#if adding === c}
        <div class="add-menu">{#each types as t}<button on:click={() => add(c, t)}>{typeLabel(t)}</button>{/each}</div>
      {/if}
      {#each col as child (child.id)}
        <div class="child" class:hidden={!child.visible} class:open={open === child.id} data-section-id={child.id}>
          <div class="child-head">
            <button class="name" aria-expanded={open === child.id} on:click={() => selectedSection.set(open === child.id ? section.id : child.id)}>{typeLabel(child.type)}<SampleTag section={child} /></button>
            <button class="icon" aria-label="Move {child.id} up" on:click={() => moveChild(section.id, child.id, -1)}>↑</button>
            <button class="icon" aria-label="Move {child.id} down" on:click={() => moveChild(section.id, child.id, 1)}>↓</button>
            <input type="checkbox" aria-label="Show {child.id}" checked={child.visible} on:change={e => setVisible(child.id, e.currentTarget.checked)} />
          </div>
          {#if open === child.id}
            <div class="body">
              <SectionEditor section={child} />
              <button class="danger" on:click={() => { removeChild(section.id, child.id); selectedSection.set(section.id); }}>Remove</button>
            </div>
          {/if}
        </div>
      {:else}
        <p class="hint">Empty</p>
      {/each}
    </div>
  {/each}
  <div class="col-actions">
    {#if cols.length < LAYOUT_RULES.limits.columns_max}<button class="link" on:click={() => addColumn(section.id)}>+ Column</button>{/if}
    {#if cols.length > LAYOUT_RULES.limits.columns_min}<button class="link" on:click={() => removeColumn(section.id)}>− Last column</button>{/if}
  </div>
</div>

<style>
  .columns  { display: flex; flex-direction: column; gap: 6px; }
  .column   { display: flex; flex-direction: column; gap: 4px; padding: 6px; border: 1px dashed #d1d5db; border-radius: 6px; }
  .head     { display: flex; justify-content: space-between; font-size: 11px; font-weight: 700; color: #6b7280; }
  .link     { border: none; background: none; padding: 0; color: #6366f1; font-size: 12px; cursor: pointer; }
  .add-menu { display: flex; flex-wrap: wrap; gap: 4px; }
  .add-menu button { padding: 3px 8px; border: 1px solid #c7d2fe; border-radius: 999px; background: #eef2ff; font-size: 11px; cursor: pointer; }
  .child    { border: 1px solid #e5e7eb; border-radius: 6px; background: #fff; }
  .child.open { border-color: #6366f1; }
  .child.hidden { opacity: 0.6; }
  .child-head { display: flex; align-items: center; gap: 2px; padding: 3px 6px; }
  .name     { flex: 1; text-align: left; border: none; background: none; font-size: 12px; font-weight: 600; cursor: pointer; }
  .icon     { width: 22px; height: 22px; border: none; background: none; cursor: pointer; color: #6b7280; }
  .body     { display: flex; flex-direction: column; gap: 8px; padding: 8px; border-top: 1px solid #f3f4f6; }
  .danger   { align-self: flex-start; border: none; background: none; color: #b91c1c; font-size: 12px; cursor: pointer; padding: 0; }
  .hint     { margin: 0; font-size: 11px; color: #9ca3af; }
  .col-actions { display: flex; gap: 12px; }
</style>
