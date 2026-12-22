<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Sites (docs/style.md §6): a site groups pages under one look and shared
  header/footer/announcement, with a home page, a search page for the header
  search box, and a default source for product rails. Pages join a site from
  the builder (Page & site).
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import {
    allPages, editSite, editingId, loadConsole, newSite, pagesInSite, patchSite, removeSite, saveSite,
    siteDraft, siteErrors, siteList, siteSaved, takeSharedFrom,
  } from '../../lib/controller/siteController.js';
  import { ispIndexes, ispPipelines } from '../../lib/stores/builderStore.js';
  import { loadIndexes, loadPipelines } from '../../lib/controller/pageController.js';
  import { previewCss, CssProblemsError } from '../../lib/repository/siteCssRepository.js';
  import { typeLabel } from '../../lib/layout/fields.js';
  import type { PageRecord } from '../../lib/types.js';
  import { starterShared } from '../../lib/sites/homeStarter.js';
  import { loadTemplates, savedTemplates, templateOf } from '../../lib/controller/templateLibrary.js';
  import { newPageUrl, templateChoices } from '../../lib/templates/templateChoices.js';
  import TemplatePicker from '../templates/TemplatePicker.svelte';
  import NewPageDialog from '../templates/NewPageDialog.svelte';
  import SiteLookPanel from './SiteLookPanel.svelte';

  /** New site: the template its first page starts from ('none' = add pages later). */
  let firstRef = 'builtin:home';
  let showNewPage = false;

  /** Creating a site with a first page: give it a header and footer, then open that page in the builder. */
  async function submit() {
    const creating = !$editingId;
    const withPage = creating && firstRef !== 'none';
    if (withPage && d && !d.shared.length) patchSite({ shared: starterShared(d.name) });
    const rec = await saveSite();
    if (rec && withPage) window.location.href = newPageUrl({ ref: firstRef, siteId: rec.id, title: 'Home' });
  }

  let cssProblems: string[] = [];
  let cssTimer: ReturnType<typeof setTimeout> | undefined;

  onMount(async () => {
    await Promise.all([loadConsole(), loadIndexes().catch(() => undefined), loadPipelines(), loadTemplates()]);
    const want = new URLSearchParams(window.location.search).get('site');
    const rec = $siteList.find(s => s.id === want);
    if (rec) editSite(rec);
  });

  $: d = $siteDraft;
  $: members = pagesInSite($allPages, $editingId);
  $: sourceValue = d?.default_source ? ('index_id' in d.default_source && d.default_source.index_id
      ? `index:${d.default_source.index_id}` : `pipeline:${(d.default_source as { pipeline_id: string }).pipeline_id}`) : '';

  function setSource(v: string) {
    const [kind, id] = v.split(':');
    patchSite({ default_source: !v ? null : kind === 'index' ? { index_id: id } : { pipeline_id: id } });
  }
  function pageBy(id: string): PageRecord | undefined { return $allPages.find(p => p.id === id); }
  function slugify(name: string) { return name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 63); }
  function onName(v: string) { patchSite({ name: v, ...(!$editingId && (!d?.slug || d.slug === slugify(d.name)) ? { slug: slugify(v) } : {}) }); }
  function onCss(source: string) {
    patchSite({ custom_css: source.trim() ? { lang: 'css', source, compiled: '', hash: '' } : null });
    clearTimeout(cssTimer);
    cssTimer = setTimeout(async () => {
      cssProblems = [];
      if (!source.trim()) return;
      try { await previewCss(source, 'css', 'site'); }
      catch (e) { cssProblems = e instanceof CssProblemsError ? e.problems.map(p => (p.line ? `Line ${p.line}: ` : '') + p.message) : [String(e)]; }
    }, 500);
  }
  const value = (e: Event) => (e.currentTarget as HTMLInputElement).value;
</script>

<div class="console">
  <header>
    <a class="back" href="/console">← Pages</a>
    <a class="back" href="/templates">Templates</a>
    <h1>Sites</h1>
    <button class="primary" on:click={() => { newSite(); firstRef = 'builtin:home'; }}>+ New site</button>
  </header>
  {#if showNewPage}<NewPageDialog siteId={$editingId} on:close={() => (showNewPage = false)} />{/if}

  <div class="cols">
    <ul class="list">
      {#each $siteList as s (s.id)}
        <li class:on={s.id === $editingId}>
          <button class="name" on:click={() => editSite(s)}>{s.config.name}<small>/s/{s.slug}</small></button>
          <a href={s.url || `/s/${s.slug}`} target="_blank" rel="noopener">Open ↗</a>
          <button class="del" aria-label="Delete {s.config.name}"
                  on:click={() => confirm(`Delete "${s.config.name}"? Its pages stay, on their own.`) && removeSite(s.id)}>🗑</button>
        </li>
      {:else}
        <li class="empty">No sites yet.</li>
      {/each}
    </ul>

    {#if d}
      <form class="editor" on:submit|preventDefault={submit}>
        <label>Name <input required maxlength="80" value={d.name} on:input={e => onName(value(e))} /></label>
        <label>Address <span class="slug">/s/<input required pattern="[a-z0-9][a-z0-9\-]*" maxlength="63" value={d.slug}
               on:input={e => patchSite({ slug: value(e) })} /></span></label>

        <SiteLookPanel />

        <fieldset>
          <legend>Shared sections</legend>
          <label>Use the header, footer and announcement of
            <select on:change={e => { const p = pageBy(value(e)); if (p) takeSharedFrom(p); e.currentTarget.value = ''; }}>
              <option value="">Choose a page…</option>
              {#each $allPages as p}<option value={p.id}>{p.config.page_title} ({p.slug || p.id})</option>{/each}
            </select>
          </label>
          <p class="hint">{d.shared.length ? d.shared.map(s => typeLabel(s.type)).join(', ') : 'None'}</p>
        </fieldset>

        <fieldset>
          <legend>Pages</legend>
          {#if !$editingId}
            <span class="pick-label">First page — choose its template</span>
            <TemplatePicker name="first-page" choices={templateChoices($savedTemplates)} bind:value={firstRef}
                            none={{ ref: 'none', label: 'No page yet — add pages later' }} />
            <p class="hint">{firstRef === 'none' ? 'Add pages later with “+ Add a page”.'
              : 'Create site opens the Home page in the builder, with a header and footer for the site.'}</p>
          {:else if members.length === 0}
            <p class="hint">No pages yet.</p>
            <button type="button" class="secondary add-page" on:click={() => (showNewPage = true)}>+ Add a page</button>
          {:else}
            <ul class="members">
              {#each members as p (p.id)}
                <li>
                  <a href={`/builder?page=${p.id}`}>{p.config.page_title || p.slug}</a>
                  <span>Template: {templateOf(p.config, $savedTemplates)?.name ?? 'none'}</span>
                </li>
              {/each}
            </ul>
            <button type="button" class="secondary add-page" on:click={() => (showNewPage = true)}>+ Add a page</button>
            <label>Home page
              <select value={d.home_page_id} on:change={e => patchSite({ home_page_id: value(e) })}>
                <option value="">First page</option>
                {#each members as p}<option value={p.id}>{p.config.page_title}</option>{/each}
              </select>
            </label>
            <label>Search page (header search goes here)
              <select value={d.search_page_id} on:change={e => patchSite({ search_page_id: value(e) })}>
                <option value="">None — no site search</option>
                {#each members.filter(p => (p.config.kind ?? 'search') === 'search') as p}<option value={p.id}>{p.config.page_title}</option>{/each}
              </select>
            </label>
          {/if}
          <label>Default source for product rails
            <select value={sourceValue} on:change={e => setSource(value(e))}>
              <option value="">None</option>
              {#each $ispIndexes as i}<option value="index:{i.id}">{i.name}</option>{/each}
              {#each $ispPipelines as p}<option value="pipeline:{p.id}">{p.name} (pipeline)</option>{/each}
            </select>
          </label>
        </fieldset>

        <fieldset>
          <legend>Site CSS</legend>
          <textarea rows="6" spellcheck="false" aria-label="Site CSS" placeholder=".isp-header {'{'} … {'}'}"
                    value={d.custom_css?.source ?? ''} on:input={e => onCss(value(e))}></textarea>
          {#if cssProblems.length}<ul class="errors">{#each cssProblems as p}<li>{p}</li>{/each}</ul>{/if}
          <p class="hint">Applies to every page in the site; a page's own CSS wins over it.</p>
        </fieldset>

        {#if $siteErrors.length}<ul class="errors" role="alert">{#each $siteErrors as e}<li>{e}</li>{/each}</ul>{/if}
        <div class="actions">
          <button class="primary" type="submit">{$editingId ? 'Save site' : 'Create site'}</button>
          {#if $siteSaved}<span class="ok">Saved</span>{/if}
        </div>
      </form>
    {/if}
  </div>
</div>

<style>
  .console { max-width: 1100px; margin: 0 auto; padding: 24px; font-size: 14px; color: #111827; }
  header   { display: flex; align-items: center; gap: 16px; margin-bottom: 20px; }
  h1       { flex: 1; font-size: 20px; }
  .back    { color: #6366f1; text-decoration: none; }
  .cols    { display: grid; grid-template-columns: 300px 1fr; gap: 24px; align-items: start; }
  .list    { list-style: none; display: flex; flex-direction: column; gap: 6px; }
  .list li { display: flex; align-items: center; gap: 8px; padding: 8px 10px; border: 1px solid #e5e7eb; border-radius: 8px; background: #fff; }
  .list li.on { border-color: #6366f1; }
  .list .empty { color: #9ca3af; }
  .name    { flex: 1; display: flex; flex-direction: column; align-items: flex-start; border: none; background: none; font: inherit; font-weight: 600; cursor: pointer; text-align: left; }
  .name small { font-weight: 400; color: #9ca3af; font-size: 12px; }
  .list a  { font-size: 12px; color: #6366f1; }
  .del     { border: none; background: none; cursor: pointer; }
  .editor  { display: flex; flex-direction: column; gap: 14px; padding: 20px; border: 1px solid #e5e7eb; border-radius: 10px; background: #fff; }
  label    { display: flex; flex-direction: column; gap: 4px; font-size: 13px; font-weight: 600; color: #374151; }
  input, select, textarea { padding: 7px 10px; border: 1px solid #d1d5db; border-radius: 6px; font: inherit; font-weight: 400; }
  textarea { font-family: ui-monospace, Menlo, monospace; font-size: 12px; }
  .slug    { display: flex; align-items: center; gap: 2px; font-weight: 400; color: #6b7280; }
  .slug input { flex: 1; }
  fieldset { display: flex; flex-direction: column; gap: 10px; padding: 12px; border: 1px solid #f3f4f6; border-radius: 8px; }
  legend   { padding: 0 4px; font-size: 12px; font-weight: 700; color: #6b7280; text-transform: uppercase; letter-spacing: 0.05em; }
  .hint    { font-size: 12px; color: #9ca3af; }
  .errors  { padding: 8px 8px 8px 24px; background: #fef2f2; color: #991b1b; border-radius: 6px; font-size: 12px; }
  .actions { display: flex; align-items: center; gap: 12px; }
  .secondary { margin-left: auto; padding: 8px 14px; border: 1px solid #c7d2fe; border-radius: 6px; background: #eef2ff; color: #3730a3; font: inherit; cursor: pointer; }
  .pick-label { font-size: 13px; font-weight: 600; color: #374151; }
  .members { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 4px; }
  .members li { display: flex; justify-content: space-between; gap: 12px; padding: 6px 8px; background: #f9fafb; border-radius: 6px; font-size: 13px; }
  .members a { color: #4f46e5; text-decoration: none; font-weight: 600; }
  .members span { color: #6b7280; font-size: 12px; }
  .add-page { align-self: flex-start; margin-left: 0; }
  .primary { padding: 8px 16px; border: none; border-radius: 6px; background: #6366f1; color: #fff; font: inherit; font-weight: 600; cursor: pointer; }
  .ok      { color: #059669; font-size: 13px; }
</style>
