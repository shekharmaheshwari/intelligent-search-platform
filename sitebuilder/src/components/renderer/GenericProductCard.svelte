<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import type { CardConfig } from '../../lib/types.js';
  import { getImageUrl } from '../../lib/helpers/imageHelper.js';
  import AddToCartButton from './AddToCartButton.svelte';
  import { parseMeta, field, colorOptions, inStock as isInStock, colorToCss } from '../../lib/helpers/itemHelper.js';

  export let item:   Record<string, any>;
  export let card:   CardConfig;
  export let accent: string = '#6366f1';
  export let rank:   number = 0;
  /** Open the quick-view modal on click instead of following the product link. */
  export let quickView = false;
  /** Set (with ``cartIndexId``) to show "Add to cart": the published page's id. */
  export let cartPageId = '';
  export let cartIndexId = '';
  /** The page's own product page for this item; when set, the card opens it. */
  export let productUrl = '';

  const dispatch = createEventDispatcher<{ cardclick: { item: Record<string, any>; rank: number } }>();

  $: meta    = parseMeta(item);
  $: get     = (f: string) => field(item, f, meta) ?? '';
  $: imgUrl  = getImageUrl(item, card.image_field);
  $: title   = get(card.title_field)   || item.title || '';
  $: price   = field(item, card.price_field, meta) ?? null;
  $: badge   = card.badge_field    ? get(card.badge_field)    : '';
  $: sub     = card.subtitle_field ? get(card.subtitle_field) : '';
  $: inStock = isInStock(item);
  $: storeUrl = card.url_field ? get(card.url_field) : '';
  $: url     = productUrl || storeUrl;
  $: colors  = colorOptions(item);

  function onClick(e: MouseEvent) {
    // Let modified clicks (new tab/window) follow the link as usual.
    if (quickView && !productUrl && !(e.metaKey || e.ctrlKey || e.shiftKey || e.button === 1)) e.preventDefault();
    dispatch('cardclick', { item, rank });
  }
</script>

<a
  class="card-link"
  href={url || undefined}
  target={url && !quickView && !productUrl ? '_blank' : undefined}
  rel="noopener noreferrer"
  role={url ? undefined : 'button'}
  tabindex={url ? undefined : 0}
  on:click={onClick}
  on:keydown={e => { if (!url && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); dispatch('cardclick', { item, rank }); } }}
>
  <article class="card" style="--accent:{accent}">
    <div class="card-img">
      {#if imgUrl}
        <img src={imgUrl} alt={title} loading="lazy" />
      {:else}
        <div class="card-img-placeholder">📦</div>
      {/if}
      {#if badge}
        <span class="card-badge">{badge}</span>
      {/if}
    </div>
    <div class="card-body">
      {#if sub}<p class="card-sub">{sub}</p>{/if}
      <h3 class="card-title">{title}</h3>
      {#if colors.length}
        <div class="card-swatches" aria-label="{colors.length} colours">
          {#each colors.slice(0, 5) as c}
            <span class="swatch" style="background:{colorToCss(c)}" title={c}></span>
          {/each}
          {#if colors.length > 5}<span class="swatch-more">+{colors.length - 5}</span>{/if}
        </div>
      {/if}
      <div class="card-footer">
        {#if card.show_price && price !== null && price !== ''}
          <span class="card-price">${Number(price).toFixed(2)}</span>
        {/if}
        {#if card.show_in_stock}
          <span class="card-stock" class:out={!inStock}>
            {inStock ? 'In stock' : 'Out of stock'}
          </span>
        {/if}
      </div>
      {#if cartPageId && cartIndexId}
        <AddToCartButton pageId={cartPageId} indexId={cartIndexId} docId={String(item.id ?? '')}
                         disabled={!inStock || price === null || price === ''} />
      {/if}
    </div>
  </article>
</a>

<style>
  /* Theme variables come from .page (lib/helpers/themeHelper.ts); fallbacks are the defaults. */
  .card-link     { display:block; height:100%; text-decoration:none; color:inherit; cursor:pointer; border-radius:var(--radius-card, 14px); }
  .card-link:focus-visible { outline:2px solid var(--accent); outline-offset:3px; }
  .card          { height:100%; display:flex; flex-direction:column; background:var(--surface, #fff);
                   border:1px solid var(--card-border, var(--border, #e7e7ec)); border-radius:var(--radius-card, 14px);
                   box-shadow:var(--card-shadow, none); overflow:hidden; text-align:var(--card-align, left);
                   transition:transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease; }
  .card-link:hover .card { transform:translateY(var(--card-lift, -3px));
                           box-shadow:var(--card-shadow-hover, 0 10px 30px #1118270f, 0 2px 6px #1118270a); }
  .card-img      { position:relative; aspect-ratio:var(--img-ratio, 1 / 1); background:var(--surface-sunken, #f6f6f8); overflow:hidden; }
  .card-img img  { position:absolute; inset:0; width:100%; height:100%; box-sizing:border-box;
                   object-fit:var(--img-fit, cover); padding:var(--img-pad, 0px); transition:transform 0.4s ease; }
  .card-link:hover .card-img img { transform:scale(var(--img-zoom, 1.04)); }
  .card-img-placeholder { position:absolute; inset:0; display:flex; align-items:center;
                           justify-content:center; font-size:40px; opacity:0.5; }
  .card-badge    { position:absolute; top:10px; left:10px; max-width:calc(100% - 20px);
                   background:var(--badge-bg, #fff); color:var(--badge-fg, #111827);
                   font-size:10px; font-weight:600; padding:4px 9px; border-radius:999px;
                   text-transform:uppercase; letter-spacing:0.05em; box-shadow:0 1px 3px #11182714;
                   white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .card-body     { flex:1; display:flex; flex-direction:column; padding:var(--card-pad, 14px 16px 16px); }
  .card-sub      { font-size:11px; font-weight:500; color:var(--text-muted, #6b7280); margin:0 0 4px;
                   text-transform:uppercase; letter-spacing:0.04em; }
  .card-title    { font-size:14px; font-weight:600; line-height:1.35; color:var(--text, #111827); margin:0 0 10px;
                   display:-webkit-box; -webkit-line-clamp:var(--title-lines, 2); line-clamp:var(--title-lines, 2);
                   -webkit-box-orient:vertical; overflow:hidden; }
  .card-swatches { display:flex; align-items:center; justify-content:var(--card-justify, flex-start); gap:5px; margin:0 0 10px; }
  .swatch        { width:14px; height:14px; border-radius:50%; box-shadow:0 0 0 1px #0000001f, inset 0 0 0 1px #ffffff40; }
  .swatch-more   { font-size:11px; color:var(--text-muted, #6b7280); }
  .card-footer   { margin-top:auto; display:flex; flex-wrap:wrap; align-items:center;
                   justify-content:var(--footer-justify, space-between); gap:4px 10px; }
  .card-price    { font-size:16px; font-weight:700; color:var(--price-color, var(--text, #111827)); letter-spacing:-0.01em; }
  .card-stock    { display:inline-flex; align-items:center; gap:5px; font-size:11px; font-weight:500; color:#15803d; }
  .card-stock::before { content:''; width:6px; height:6px; border-radius:50%; background:currentColor; }
  .card-stock.out { color:#b91c1c; }
</style>
