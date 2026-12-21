<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Theme packages (docs/style.md §5): built-in presets and the saved library.
  Choosing one shows what would change before it is applied; applying is undoable.
  Export/import as .json; "Save as theme" adds the page's look to the library.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { PRESETS } from '../../themes/index.js';
  import { describeSummary } from '../../lib/themes/applyTheme.js';
  import {
    applyPending, cancelPending, exportThemeFile, importThemeFile, library, loadLibrary, pendingTheme, previewTheme,
    removeFromLibrary, saveCurrentAsTheme, themeErrors, undoConfig, undoTheme,
  } from '../../lib/controller/themeController.js';

  let fileEl: HTMLInputElement;
  let name = '';
  let busy = false;

  onMount(loadLibrary);

  async function choose(pkg: unknown) {
    busy = true;
    try { await previewTheme(pkg); } finally { busy = false; }
  }
  async function onFile(e: Event) {
    const f = (e.currentTarget as HTMLInputElement).files?.[0];
    if (f) { busy = true; try { await importThemeFile(f); } finally { busy = false; fileEl.value = ''; } }
  }
</script>

<div class="divider"></div>
<span class="section-label">Themes</span>

<div class="grid">
  {#each PRESETS as p}
    <button class="theme" title={p.description} disabled={busy} on:click={() => choose(p)}>
      <span class="swatch" style="background:{p.theme.background ?? '#f7f7f9'}">
        <i style="background:{p.accent_color ?? '#6366f1'}"></i><i style="background:{p.theme.text_color ?? '#111827'}"></i>
      </span>
      {p.name}
    </button>
  {/each}
  {#each $library as t (t.id)}
    <span class="saved">
      <button class="theme" disabled={busy} on:click={() => choose(t.package)}>{t.name}</button>
      <button class="x" aria-label="Delete theme {t.name}" on:click={() => confirm(`Delete "${t.name}"?`) && removeFromLibrary(t.id)}>✕</button>
    </span>
  {/each}
</div>

{#if $pendingTheme}
  <div class="pending" role="dialog" aria-label="Apply theme">
    <strong>Apply “{$pendingTheme.pkg.name}”?</strong>
    <span>{describeSummary($pendingTheme.summary)}</span>
    {#if $pendingTheme.summary.hidden.length}
      <span class="hint">Kept from previous layout (hidden): {$pendingTheme.summary.hidden.join(', ')}</span>
    {/if}
    {#if $pendingTheme.summary.added.length}
      <span class="hint">New sections show sample content in the preview until you edit them.</span>
    {/if}
    <div class="actions">
      <button class="primary" on:click={applyPending}>Apply</button>
      <button on:click={cancelPending}>Cancel</button>
    </div>
  </div>
{/if}

{#if $themeErrors.length}
  <ul class="errors" role="alert">{#each $themeErrors as e}<li>{e}</li>{/each}</ul>
{/if}

{#if $undoConfig}<button class="link" on:click={undoTheme}>Undo theme</button>{/if}

<div class="row">
  <input type="text" placeholder="Theme name" aria-label="Theme name" bind:value={name} maxlength="80" />
  <button disabled={!name.trim()} on:click={() => saveCurrentAsTheme(name)}>Save as theme</button>
</div>
<div class="row">
  <button on:click={() => exportThemeFile(name || 'My theme')}>Export .json</button>
  <button on:click={() => fileEl.click()} disabled={busy}>Import .json</button>
  <input bind:this={fileEl} type="file" accept="application/json,.json" hidden on:change={onFile} />
</div>
<span class="hint">Themes carry colours, fonts, layout and CSS — never your logo, photos or text.</span>

<style>
  .divider       { border: none; border-top: 1px solid #e5e7eb; margin: 0; }
  .section-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #6b7280; }
  .hint          { font-size: 11px; color: #9ca3af; }
  .grid          { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }
  .theme         { display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 6px 4px; width: 100%;
                   border: 1px solid #e5e7eb; border-radius: 6px; background: #fff; font-size: 11px; cursor: pointer; }
  .theme:hover   { border-color: #6366f1; }
  .swatch        { display: flex; gap: 3px; padding: 6px; width: 100%; justify-content: center; border-radius: 4px; box-sizing: border-box; }
  .swatch i      { width: 12px; height: 12px; border-radius: 50%; }
  .saved         { position: relative; }
  .x             { position: absolute; top: 2px; right: 2px; border: none; background: none; font-size: 10px; color: #9ca3af; cursor: pointer; }
  .pending       { display: flex; flex-direction: column; gap: 6px; padding: 10px; border: 1px solid #c7d2fe; border-radius: 6px; background: #eef2ff; font-size: 12px; }
  .actions, .row { display: flex; gap: 6px; }
  .row input     { flex: 1; min-width: 0; padding: 5px 8px; border: 1px solid #d1d5db; border-radius: 6px; font-size: 12px; }
  button         { padding: 5px 10px; border: 1px solid #d1d5db; border-radius: 6px; background: #fff; font-size: 12px; cursor: pointer; }
  .primary       { background: #6366f1; border-color: #6366f1; color: #fff; }
  .link          { align-self: flex-start; border: none; padding: 0; color: #6366f1; background: none; }
  .errors        { margin: 0; padding: 6px 8px 6px 22px; font-size: 12px; color: #991b1b; background: #fef2f2; border-radius: 6px; }
</style>
