<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  Header links editor: label and link for each, in order.
-->
<script lang="ts">
  import { config, patchConfig } from '../../lib/stores/builderStore.js';
  import { safeLink } from '../../lib/banner/banner.js';
  import { addLink, moveLink, removeLink, updateLink, MAX_LABEL, MAX_NAV_LINKS, type NavLink } from '../../lib/nav/navLinks.js';

  $: links = ($config.nav_links ?? []) as NavLink[];
  const set = (next: NavLink[]) => patchConfig({ nav_links: next });
</script>

<div class="field-group">
  <span class="group-label">Header links</span>
  {#each links as l, i}
    <div class="link-row">
      <input type="text" class="link-label" value={l.label} maxlength={MAX_LABEL} aria-label="Link {i + 1} label"
             on:input={e => set(updateLink(links, i, { label: e.currentTarget.value }))} />
      <input type="text" class="link-url" value={l.url} placeholder="/shop or https://…" aria-label="Link {i + 1} address"
             on:input={e => set(updateLink(links, i, { url: e.currentTarget.value }))} />
      <div class="link-actions">
        <button type="button" on:click={() => set(moveLink(links, i, -1))} disabled={i === 0} aria-label="Move {l.label} left">↑</button>
        <button type="button" on:click={() => set(moveLink(links, i, 1))} disabled={i === links.length - 1} aria-label="Move {l.label} right">↓</button>
        <button type="button" on:click={() => set(removeLink(links, i))} aria-label="Remove {l.label}">✕</button>
      </div>
      {#if l.url && !safeLink(l.url)}<span class="err">Use a web address, a path like /shop, #section or mailto:.</span>{/if}
    </div>
  {/each}
  <button type="button" class="add-link" on:click={() => set(addLink(links))} disabled={links.length >= MAX_NAV_LINKS}>
    + Add link
  </button>
  {#if !links.length}<span class="hint">Add Home, Shop, Contact… They show in the header between the logo and the search bar.</span>{/if}
</div>

<style>
  .link-row    { display:grid; grid-template-columns:1fr 1.4fr auto; gap:6px; align-items:center; margin-bottom:6px; }
  .link-row input { min-width:0; }
  .link-row .err { grid-column:1 / -1; }
  .link-actions { display:flex; gap:2px; }
  .link-actions button { padding:4px 6px; border:1px solid #e5e7eb; background:#fff; border-radius:6px; cursor:pointer; font-size:12px; }
  .link-actions button:disabled { opacity:.35; cursor:default; }
  .add-link    { align-self:flex-start; padding:6px 12px; border:1px dashed #cbd5e1; background:#fff; border-radius:8px; cursor:pointer; font-size:13px; }
  .add-link:disabled { opacity:.5; cursor:default; }
</style>
