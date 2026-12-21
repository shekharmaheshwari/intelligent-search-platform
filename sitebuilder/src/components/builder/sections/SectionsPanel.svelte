<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Sections editor (docs/style.md §2): regions in page order, the sections in
  each, and their variant, visibility, order, content and settings. Uses the
  same rules as the backend; see lib/controller/layoutController.ts.
-->
<script lang="ts">
  import { onDestroy, tick } from 'svelte';
  import { config } from '../../../lib/stores/builderStore.js';
  import { builderView } from '../../../lib/stores/builderStore.js';
  import {
    addSection, addableTypes, canRemove, customiseLayout, draftLayout, layoutErrors, moveSection, moveToRegion,
    removeSection, resetLayout, setAside, setVisible,
  } from '../../../lib/controller/layoutController.js';
  import { LAYOUT_RULES, REGION_ORDER, type Region, type Section, type SectionType } from '../../../lib/layout/schema.js';
  import { typeLabel } from '../../../lib/layout/fields.js';
  import SectionEditor from './SectionEditor.svelte';
  import ColumnsEditor from './ColumnsEditor.svelte';
  import SampleTag from './SampleTag.svelte';
  import { selectedSection, topLevelOf } from '../../../lib/stores/sectionFocusStore.js';

  const REGION_LABEL: Record<Region, string> = {
    top: 'Top', lead: 'Lead', aside: 'Side column', main: 'Main', tail: 'Below results', bottom: 'Bottom',
  };

  let adding: Region | null = null;
  let panel: HTMLElement;
  $: open = topLevelOf($draftLayout?.sections ?? [], $selectedSection);
  $: reveal($selectedSection);
  /** Chosen on the page: bring its settings into view here. */
  async function reveal(id: string | null) {
    await tick();
    if (id) panel?.querySelector(`[data-section-id="${CSS.escape(id)}"]`)?.scrollIntoView({ block: 'nearest' });
  }
  onDestroy(() => selectedSection.set(null));

  $: layout = $draftLayout;
  $: byRegion = REGION_ORDER.map(r => ({ region: r, sections: (layout?.sections ?? []).filter(s => s.region === r) }));
  // Recomputed whenever the layout changes, so the add menus stay accurate.
  $: addable = (r: Region): SectionType[] => (layout ? addableTypes(r) : []);
  $: void $config;

  function regionsFor(s: Section): Region[] {
    const spec = LAYOUT_RULES.types[s.type];
    return spec.variant_regions?.[s.style.variant] ?? spec.regions;
  }
  function onRegion(id: string, e: Event) { moveToRegion(id, (e.currentTarget as HTMLSelectElement).value as Region); }
  function add(type: SectionType, region: Region) {
    const id = addSection(type, region);
    adding = null;
    if (id) selectedSection.set(id);
  }
</script>

<div class="divider"></div>
<span class="section-label">Layout & sections</span>

{#if !layout}
  <p class="hint">This page uses the automatic layout from its blocks and theme settings.</p>
  <button class="primary" on:click={customiseLayout}>Customise sections</button>
{:else}
  <div class="row">
    <span class="group-label">Side column</span>
    <select aria-label="Side column" value={layout.aside} on:change={e => setAside(e.currentTarget.value === 'right' ? 'right' : e.currentTarget.value === 'hidden' ? 'hidden' : 'left')}>
      <option value="left">Left</option><option value="right">Right</option><option value="hidden">Hidden</option>
    </select>
  </div>

  <div class="regions" bind:this={panel}>
  {#each byRegion as { region, sections }}
    <div class="region" data-region={region}>
      <div class="region-head">
        <span>{REGION_LABEL[region]}</span>
        {#if addable(region).length}
          <button class="link" on:click={() => (adding = adding === region ? null : region)} aria-expanded={adding === region}>+ Add</button>
        {/if}
      </div>
      {#if adding === region}
        <div class="add-menu">
          {#each addable(region) as t}<button on:click={() => add(t, region)}>{typeLabel(t)}</button>{/each}
        </div>
      {/if}
      {#each sections as s (s.id)}
        <div class="section" class:hidden={!s.visible} class:open={open === s.id} data-section-id={s.id}>
          <div class="section-head">
            <button class="name" on:click={() => selectedSection.set(open === s.id ? null : s.id)} aria-expanded={open === s.id}>
              {typeLabel(s.type)}{#if s.role !== s.type}<small> · {s.role}</small>{/if}<SampleTag section={s} />
            </button>
            <button class="icon" title="Move up" aria-label="Move {s.id} up" on:click={() => moveSection(s.id, -1)}>↑</button>
            <button class="icon" title="Move down" aria-label="Move {s.id} down" on:click={() => moveSection(s.id, 1)}>↓</button>
            <label class="icon" title={s.visible ? 'Shown' : 'Hidden'}>
              <input type="checkbox" aria-label="Show {s.id}" checked={s.visible} on:change={e => setVisible(s.id, e.currentTarget.checked)} />
            </label>
          </div>
          {#if open === s.id}
            <div class="section-body">
              <SectionEditor section={s}>
                {#if regionsFor(s).length > 1}
                  <label class="sub">Region
                    <select value={s.region} on:change={e => onRegion(s.id, e)}>
                      {#each regionsFor(s) as r}<option value={r}>{REGION_LABEL[r]}</option>{/each}
                    </select>
                  </label>
                {/if}
              </SectionEditor>
              {#if s.children}<ColumnsEditor section={s} />{/if}
              {#if canRemove(s)}
                <button class="danger" on:click={() => { removeSection(s.id); selectedSection.set(null); }}>Remove section</button>
              {/if}
            </div>
          {/if}
        </div>
      {/each}
    </div>
  {/each}

  </div>

  {#if $layoutErrors.length}
    <ul class="errors" role="alert">{#each $layoutErrors as e}<li>{e}</li>{/each}</ul>
  {/if}
  <span class="hint">Header, hero and announcement text now come from these sections.
    <button class="link" on:click={() => builderView.set('preview')}>Preview the page</button></span>
  <button class="link reset" on:click={() => { if (confirm('Go back to the automatic layout? Section edits are lost.')) resetLayout(); }}>
    Reset to automatic layout
  </button>
{/if}

<style>
  .divider       { border: none; border-top: 1px solid #e5e7eb; margin: 0; }
  .section-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #6b7280; }
  .group-label   { font-size: 12px; font-weight: 600; color: #374151; }
  .hint          { margin: 0; font-size: 11px; color: #9ca3af; }
  .row           { display: flex; align-items: center; justify-content: space-between; }
  select         { padding: 4px 6px; border: 1px solid #d1d5db; border-radius: 6px; font-size: 12px; }
  .primary       { align-self: flex-start; padding: 6px 12px; border: none; border-radius: 6px; background: #6366f1; color: #fff; font-size: 12px; cursor: pointer; }
  .regions       { display: flex; flex-direction: column; gap: 12px; }
  .region        { display: flex; flex-direction: column; gap: 4px; }
  .region-head   { display: flex; justify-content: space-between; font-size: 11px; font-weight: 700; color: #6b7280; text-transform: uppercase; letter-spacing: 0.04em; }
  .link          { border: none; background: none; padding: 0; color: #6366f1; font-size: 12px; cursor: pointer; text-transform: none; letter-spacing: 0; }
  .add-menu      { display: flex; flex-wrap: wrap; gap: 4px; }
  .add-menu button { padding: 3px 8px; border: 1px solid #c7d2fe; border-radius: 999px; background: #eef2ff; font-size: 11px; cursor: pointer; }
  .section       { border: 1px solid #e5e7eb; border-radius: 6px; background: #fff; }
  .section.open { border-color: #6366f1; }
  .section.hidden { opacity: 0.6; }
  .section-head  { display: flex; align-items: center; gap: 2px; padding: 4px 6px; }
  .name          { flex: 1; text-align: left; border: none; background: none; font-size: 12px; font-weight: 600; cursor: pointer; padding: 2px; }
  .name small    { font-weight: 400; color: #9ca3af; }
  .icon          { display: inline-flex; align-items: center; justify-content: center; width: 22px; height: 22px; border: none; background: none; font-size: 12px; cursor: pointer; color: #6b7280; }
  .section-body  { display: flex; flex-direction: column; gap: 8px; padding: 8px; border-top: 1px solid #f3f4f6; }
  .sub           { display: flex; align-items: center; justify-content: space-between; font-size: 12px; color: #374151; }
  .danger        { align-self: flex-start; border: none; background: none; color: #b91c1c; font-size: 12px; cursor: pointer; padding: 0; }
  .errors        { margin: 0; padding: 6px 8px 6px 22px; font-size: 12px; color: #991b1b; background: #fef2f2; border-radius: 6px; }
  .reset         { align-self: flex-start; color: #6b7280; }
</style>
