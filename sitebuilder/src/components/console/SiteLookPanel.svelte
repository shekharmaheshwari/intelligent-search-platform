<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The site's look (docs/style.md §6): take it from a page or from a theme. Both
  menus keep showing the current choice, and a status line says what was applied
  and whether it still needs saving.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { allPages, copyLookFrom, editingId, patchSite, siteDraft, siteSaved } from '../../lib/controller/siteController.js';
  import { listThemes, type ThemeRecord } from '../../lib/repository/themesRepository.js';
  import { siteLookFrom, themeChoices, themeOf } from '../../lib/sites/siteTheme.js';

  let library: ThemeRecord[] = [];
  onMount(() => { listThemes().then(l => (library = l)).catch(() => undefined); });

  $: themes = themeChoices(library);

  let box: HTMLElement;
  onMount(() => { if (window.location.hash === '#look') box?.scrollIntoView({ block: 'center' }); });   // linked from a page

  // The site stores the look, not where it came from: a theme is recognised by
  // comparing looks, so it still shows after a reload. A page is remembered
  // only while this site is open.
  let pageKey = '';
  let themeKey = '';
  let applied = '';
  let siteId = $editingId;
  $: if ($editingId !== siteId) {
    if (siteId || !$siteSaved) { pageKey = ''; themeKey = ''; applied = ''; }   // not when a new site gets its id
    siteId = $editingId;
  }
  $: d = $siteDraft;
  $: shownTheme = pageKey || !d ? '' : themeKey || (themeOf(d, library)?.key ?? '');

  function choosePage(id: string) {
    const page = $allPages.find(p => p.id === id);
    if (!page) return;
    copyLookFrom(page);
    pageKey = id; themeKey = '';
    applied = `Look copied from “${page.config.page_title}”.`;
  }
  function chooseTheme(key: string) {
    const t = themes.find(x => x.key === key);
    if (!t || !d) return;
    patchSite(siteLookFrom(t.pkg, d));
    themeKey = key; pageKey = '';
    applied = `“${t.name}” theme applied to every page.`;
  }
</script>

{#if d}
  <fieldset id="look" bind:this={box}>
    <legend>Look</legend>
    <p class="hint">Choose one: copy a page's look, or apply a theme.</p>
    <label>Copy colours, fonts and theme CSS from
      <select value={pageKey} on:change={e => choosePage(e.currentTarget.value)}>
        <option value="" disabled>Choose a page…</option>
        {#each $allPages as p}<option value={p.id}>{p.config.page_title} ({p.slug || p.id})</option>{/each}
      </select>
    </label>
    <label>Apply a theme to every page
      <select aria-label="Site theme" value={shownTheme} on:change={e => chooseTheme(e.currentTarget.value)}>
        <option value="" disabled>Choose a theme…</option>
        <optgroup label="Built in">{#each themes.filter(t => !t.saved) as t (t.key)}<option value={t.key}>{t.name}</option>{/each}</optgroup>
        {#if library.length}<optgroup label="Your themes">{#each themes.filter(t => t.saved) as t (t.key)}<option value={t.key}>{t.name}</option>{/each}</optgroup>{/if}
      </select>
    </label>
    <span class="swatches"><i style="background:{d.accent_color}"></i><i style="background:{d.theme.background}"></i><i style="background:{d.theme.text_color}"></i></span>
    <p class="status" role="status">{applied}{applied ? ($siteSaved ? ' Saved.' : ' Save the site to keep it.') : ''}</p>
  </fieldset>
{/if}

<style>
  fieldset { display: flex; flex-direction: column; gap: 10px; padding: 12px; border: 1px solid #f3f4f6; border-radius: 8px; }
  legend   { padding: 0 4px; font-size: 12px; font-weight: 700; color: #6b7280; text-transform: uppercase; letter-spacing: 0.05em; }
  label    { display: flex; flex-direction: column; gap: 4px; font-size: 13px; font-weight: 600; color: #374151; }
  select   { padding: 7px 10px; border: 1px solid #d1d5db; border-radius: 6px; font: inherit; font-weight: 400; }
  .swatches   { display: flex; gap: 4px; }
  .swatches i { width: 18px; height: 18px; border-radius: 50%; border: 1px solid #e5e7eb; }
  .hint    { margin: 0; font-size: 13px; color: #4b5563; }
  .status  { margin: 0; font-size: 13px; color: #047857; }
  .status:empty { display: none; }
</style>
