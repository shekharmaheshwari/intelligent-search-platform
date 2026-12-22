<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { fetchPages, deletePage } from '../../lib/repository/pagesRepository.js';
  import type { PageRecord } from '../../lib/types.js';
  import { loadSites, sites } from '../../lib/controller/pageSiteController.js';
  import { pageUrl } from '../../lib/sites/pageUrl.js';
  import { loadTemplates, savedTemplates, templateOf } from '../../lib/controller/templateLibrary.js';
  import NewPageDialog from '../templates/NewPageDialog.svelte';

  let showNew = false;

  let pages: PageRecord[] = [];
  let loading = true;
  let error   = '';
  let deleting: string | null = null;

  onMount(async () => {
    loadTemplates();
    try {
      [pages] = await Promise.all([fetchPages(), loadSites()]);
    } catch (e: any) {
      error = e.message;
    } finally {
      loading = false;
    }
  });

  async function remove(p: PageRecord) {
    if (!confirm(`Delete "${p.config.page_title}"?`)) return;
    deleting = p.id;
    try {
      await deletePage(p.id);
      pages = pages.filter(x => x.id !== p.id);
    } finally {
      deleting = null;
    }
  }

  function accent(p: PageRecord) {
    return p.config.accent_color || '#6366f1';
  }
</script>

<div class="console">
  <header class="topbar">
    <div class="brand">
      <span class="logo">✦ Site Builder</span>
      <span class="divider">/</span>
      <span class="section">All Pages</span>
    </div>
    <a class="btn-new" href="/templates" style="margin-left:auto;margin-right:8px;background:#fff;color:#6366f1;border:1px solid #c7d2fe">Templates</a>
    <a class="btn-new" href="/sites" style="margin-right:8px;background:#fff;color:#6366f1;border:1px solid #c7d2fe">Sites</a>
    <button class="btn-new" on:click={() => (showNew = true)}>+ New Page</button>
  </header>
  {#if showNew}<NewPageDialog on:close={() => (showNew = false)} />{/if}

  <main class="content">
    {#if loading}
      <div class="state-msg">Loading pages…</div>
    {:else if error}
      <div class="state-msg error">{error}</div>
    {:else if pages.length === 0}
      <div class="empty">
        <p class="empty-title">No pages yet</p>
        <p class="empty-sub">Create your first page in the builder.</p>
        <button class="btn-new" on:click={() => (showNew = true)}>+ New Page</button>
      </div>
    {:else}
      <div class="page-grid">
        {#each pages as p}
          <div class="page-card" style="--accent:{accent(p)}">
            <!-- Colour swatch header -->
            <div class="card-swatch" style="background:{accent(p)}">
              <span class="swatch-title">{p.config.page_title}</span>
            </div>

            <div class="card-body">
              <div class="meta-row">
                <span class="meta-label">{p.pipeline_id ? 'Pipeline' : 'Index'}</span>
                <span class="meta-val">{p.pipeline_id || p.index_id}</span>
              </div>
              {#if p.config.slug}
                <div class="meta-row">
                  <span class="meta-label">Slug</span>
                  <span class="meta-val">{p.config.slug}</span>
                </div>
              {/if}
              <div class="meta-row">
                <span class="meta-label">Template</span>
                <span class="meta-val tpl-val">{templateOf(p.config, $savedTemplates)?.name ?? 'None'}</span>
              </div>
              <div class="meta-row">
                <span class="meta-label">Facets</span>
                <span class="meta-val">{p.config.facets.length} active</span>
              </div>
              <div class="meta-row">
                <span class="meta-label">Chat</span>
                <span class="meta-val">{p.config.chat?.enabled ? '✓ on' : 'off'}</span>
              </div>
              <div class="meta-row url-row">
                <span class="meta-label">URL</span>
                <a class="url-link" href={pageUrl(p, $sites)} target="_blank" rel="noopener">{pageUrl(p, $sites)}</a>
              </div>
            </div>

            <div class="card-actions">
              <a class="btn-open" href={pageUrl(p, $sites)} target="_blank" rel="noopener"
                 style="background:{accent(p)}">Open ↗</a>
              <a class="btn-edit" href={`/builder?page=${p.id}`}>Edit</a>
              <button class="btn-delete" on:click={() => remove(p)}
                      disabled={deleting === p.id}>
                {deleting === p.id ? '…' : '🗑'}
              </button>
            </div>
          </div>
        {/each}
      </div>
    {/if}
  </main>
</div>

<style>
  .console   { min-height:100vh; display:flex; flex-direction:column; font-family:system-ui,sans-serif;
               background:#f3f4f6; }

  /* topbar */
  .topbar    { display:flex; align-items:center; justify-content:space-between;
               padding:14px 28px; background:#fff; border-bottom:1px solid #e5e7eb; }
  .brand     { display:flex; align-items:center; gap:8px; }
  .logo      { font-size:15px; font-weight:700; color:#6366f1; }
  .divider   { color:#d1d5db; font-size:18px; }
  .section   { font-size:15px; font-weight:600; color:#374151; }

  .btn-new   { padding:8px 18px; background:#6366f1; color:#fff; border:none; border-radius:7px;
               font-size:13px; font-weight:600; cursor:pointer; text-decoration:none;
               display:inline-block; }
  .btn-new:hover { background:#4f46e5; }

  /* content */
  .content   { flex:1; padding:32px 28px; }
  .state-msg { text-align:center; padding:80px; font-size:14px; color:#9ca3af; }
  .state-msg.error { color:#dc2626; }

  /* empty state */
  .empty      { text-align:center; padding:80px 20px; }
  .empty-title { font-size:18px; font-weight:700; color:#111; margin:0 0 8px; }
  .empty-sub   { font-size:14px; color:#6b7280; margin:0 0 24px; }

  /* grid */
  .page-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(300px, 1fr)); gap:20px; }

  /* card */
  .page-card  { background:#fff; border-radius:12px; overflow:hidden;
                box-shadow:0 1px 4px #0000000d; display:flex; flex-direction:column; }
  .card-swatch { padding:20px 18px; display:flex; align-items:flex-end; min-height:80px; }
  .swatch-title { font-size:16px; font-weight:700; color:#fff;
                  text-shadow:0 1px 3px #0003; }

  .card-body  { flex:1; padding:16px 18px; display:flex; flex-direction:column; gap:8px; }
  .meta-row   { display:flex; align-items:baseline; gap:8px; }
  .meta-label { font-size:10px; font-weight:700; text-transform:uppercase; letter-spacing:0.06em;
                color:#9ca3af; width:64px; flex-shrink:0; }
  .meta-val   { font-size:12px; color:#374151; }
  .url-row    { align-items:center; margin-top:4px; }
  .url-link   { font-size:11px; color:#6366f1; text-decoration:none; overflow:hidden;
                text-overflow:ellipsis; white-space:nowrap; max-width:220px; }
  .url-link:hover { text-decoration:underline; }

  .card-actions { display:flex; gap:6px; padding:12px 18px;
                  border-top:1px solid #f3f4f6; }
  .btn-open   { padding:7px 14px; color:#fff; border:none; border-radius:6px;
                font-size:12px; font-weight:600; cursor:pointer; text-decoration:none; }
  .btn-edit   { padding:7px 14px; background:#f3f4f6; color:#374151; border:none; border-radius:6px;
                font-size:12px; font-weight:600; cursor:pointer; text-decoration:none; }
  .btn-edit:hover { background:#e5e7eb; }
  .btn-delete { margin-left:auto; padding:7px 10px; background:none; border:1px solid #e5e7eb;
                border-radius:6px; cursor:pointer; font-size:13px; color:#9ca3af; }
  .btn-delete:hover { background:#fef2f2; border-color:#fecaca; color:#dc2626; }
  .btn-delete:disabled { opacity:0.4; cursor:not-allowed; }

  @media (max-width:600px) {
    .content  { padding:20px 16px; }
    .topbar   { padding:12px 16px; }
  }
</style>
