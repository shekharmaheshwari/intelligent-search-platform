<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  One product field, drawn in its display style. Spec rows are drawn by the
  a cell as a table, and galleries by PdpGallery.
-->
<script lang="ts">
  import { formatPrice } from '../../../lib/helpers/itemHelper.js';
  import type { PdpStyle } from '../../../lib/pdp/pdpTypes.js';
  import { asList, asText, isTrue, safeLink } from '../../../lib/pdp/pdpValues.js';

  export let style: PdpStyle;
  export let label: string;
  export let value: unknown;
  export let name: string;

  $: text = asText(value);
</script>

{#if style === 'heading'}
  <h1 class="pdp-heading" data-field={name}>{text}</h1>
{:else if style === 'price'}
  <p class="pdp-price" data-field={name}>{formatPrice(value) || text}</p>
{:else if style === 'badge'}
  <p class="pdp-badge" data-field={name}>{text}</p>
{:else if style === 'stock'}
  <p class="pdp-stock" class:out={!isTrue(value)} data-field={name}>{isTrue(value) ? 'In stock' : 'Out of stock'}</p>
{:else if style === 'list'}
  <div class="pdp-list" data-field={name}>
    <p class="pdp-label">{label}</p>
    <ul>{#each asList(value) as item}<li>{item}</li>{/each}</ul>
  </div>
{:else if style === 'richtext'}
  <section class="pdp-richtext" data-field={name}>
    <h2>{label}</h2>
    <p>{text}</p>
  </section>
{:else if style === 'link'}
  {#if safeLink(value)}
    <a class="pdp-link" data-field={name} href={safeLink(value)} target="_blank" rel="noopener">{label} ↗</a>
  {/if}
{:else}
  <p class="pdp-text" data-field={name}><span class="pdp-label">{label}</span> {text}</p>
{/if}

<style>
  p { margin: 0; }
  .pdp-heading  { margin: 0; font-size: var(--pdp-font-size, clamp(24px, 3vw, 34px)); line-height: 1.15; color: var(--pdp-color, var(--text, #111827)); }
  .pdp-price    { font-size: var(--pdp-font-size, 26px); font-weight: 700; color: var(--pdp-color, var(--price-color, var(--text, #111827))); }
  .pdp-badge    { font-size: var(--pdp-font-size, 12px); font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--pdp-color, var(--accent, #6366f1)); }
  .pdp-stock    { align-self: flex-start; font-size: var(--pdp-font-size, 13px); font-weight: 600; padding: 4px 10px; border-radius: 999px;
                  background: color-mix(in srgb, #16a34a 12%, transparent); color: #15803d; }
  .pdp-stock.out { background: color-mix(in srgb, #dc2626 12%, transparent); color: #b91c1c; }
  .pdp-label    { font-size: 13px; font-weight: 600; color: var(--text-muted, #6b7280); }
  .pdp-list ul  { margin: 6px 0 0; padding-left: 20px; line-height: 1.6; color: var(--text, #111827); }
  .pdp-richtext h2 { margin: 0 0 6px; font-size: 16px; color: var(--pdp-color, var(--text, #111827)); }
  .pdp-richtext p  { line-height: 1.65; color: var(--text, #111827); white-space: pre-line; }
  .pdp-link     { font-size: var(--pdp-font-size, 14px); color: var(--pdp-color, var(--accent, #6366f1)); font-weight: 600; }
  .pdp-text     { font-size: var(--pdp-font-size, 14px); color: var(--pdp-color, var(--text, #111827)); }
</style>
