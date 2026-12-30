<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The two page items about where the shopper came from: "← Back" (kind back)
  and the trail store › tab › product (kind crumbs). Each is placed in the grid
  like a field.
-->
<script lang="ts">
  import type { Crumb } from '../../../lib/pdp/pdpLinks.js';

  export let kind: 'back' | 'crumbs';
  export let backHref = '';
  export let crumbs: Crumb[] = [];
  /** The product, last in the trail. */
  export let title = '';
</script>

{#if kind === 'back'}
  {#if backHref}<a class="crumb-back" href={backHref}>← Back</a>{/if}
{:else if crumbs.length || title}
  <nav class="pdp-crumbs" aria-label="Breadcrumb">
    <ol class="crumb-trail">
      {#each crumbs as c}<li><a href={c.href}>{c.label}</a></li>{/each}
      {#if title}<li aria-current="page">{title}</li>{/if}
    </ol>
  </nav>
{/if}

<style>
  .crumb-back, .pdp-crumbs { font-size: var(--pdp-font-size, 13px); color: var(--pdp-color, var(--text-muted, #6b7280)); }
  a { color: var(--pdp-color, var(--accent, #6366f1)); text-decoration: none; }
  a:hover { text-decoration: underline; }
  .crumb-trail { display: flex; flex-wrap: wrap; justify-content: var(--pdp-align, flex-start); gap: 6px; list-style: none; margin: 0; padding: 0; min-width: 0; }
  .crumb-trail li { display: flex; gap: 6px; min-width: 0; }
  .crumb-trail li + li::before { content: '›'; color: var(--text-muted, #9ca3af); }
  .crumb-trail li[aria-current] { color: var(--text, #111827); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
