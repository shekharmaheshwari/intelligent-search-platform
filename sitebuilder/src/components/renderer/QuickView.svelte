<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import { quickViewItem } from '../../lib/stores/searchStore.js';
  import type { CardConfig } from '../../lib/types.js';
  import { parseMeta, field, allImages, colorOptions, inStock, formatPrice, colorToCss } from '../../lib/helpers/itemHelper.js';

  export let card:   CardConfig;
  export let accent: string = '#6366f1';

  let imgIdx = 0;
  let selectedColor = '';
  let lastId: unknown = null;

  $: item = $quickViewItem;
  $: if (item && item.id !== lastId) { lastId = item.id; imgIdx = 0; selectedColor = colorOptions(item)[0] ?? ''; }
  $: meta    = item ? parseMeta(item) : {};
  $: images  = item ? allImages(item, card.image_field) : [];
  $: colors  = item ? colorOptions(item) : [];
  $: title   = item ? (field(item, card.title_field, meta) || item.title || '') : '';
  $: sub     = item && card.subtitle_field ? field(item, card.subtitle_field, meta) ?? '' : '';
  $: badge   = item && card.badge_field ? field(item, card.badge_field, meta) ?? '' : '';
  $: price   = item ? formatPrice(field(item, card.price_field, meta)) : '';
  $: stock   = item ? inStock(item) : true;
  $: url     = item ? (card.url_field ? field(item, card.url_field, meta) : '') || item.url || '' : '';
  $: description = item ? String(meta.description ?? item.description ?? item.content ?? '').trim() : '';

  function close() { quickViewItem.set(null); lastId = null; }
  function next()  { if (images.length) imgIdx = (imgIdx + 1) % images.length; }
  function prev()  { if (images.length) imgIdx = (imgIdx - 1 + images.length) % images.length; }

  function onKeydown(e: KeyboardEvent) {
    if (!item) return;
    if (e.key === 'Escape')     close();
    if (e.key === 'ArrowRight') next();
    if (e.key === 'ArrowLeft')  prev();
  }
</script>

<svelte:window on:keydown={onKeydown} />

{#if item}
  <div class="qv-overlay" on:click={close} role="presentation"></div>
  <div class="qv" role="dialog" aria-modal="true" aria-label={title} style="--accent:{accent}">
    <button class="qv-close" on:click={close} aria-label="Close">✕</button>

    <div class="qv-gallery">
      <div class="qv-main">
        {#if images.length}
          <img src={images[imgIdx]} alt={title} />
          {#if images.length > 1}
            <button class="qv-nav qv-prev" on:click={prev} aria-label="Previous image">‹</button>
            <button class="qv-nav qv-next" on:click={next} aria-label="Next image">›</button>
          {/if}
        {:else}
          <div class="qv-placeholder">📦</div>
        {/if}
      </div>
      {#if images.length > 1}
        <div class="qv-thumbs">
          {#each images.slice(0, 8) as src, i}
            <button class="qv-thumb" class:qv-thumb-on={i === imgIdx} on:click={() => (imgIdx = i)}>
              <img {src} alt="" loading="lazy" />
            </button>
          {/each}
        </div>
      {/if}
    </div>

    <div class="qv-info">
      {#if badge}<span class="qv-badge">{badge}</span>{/if}
      {#if sub}<p class="qv-sub">{sub}</p>{/if}
      <h2 class="qv-title">{title}</h2>
      {#if card.show_price && price}<p class="qv-price">{price}</p>{/if}
      {#if card.show_in_stock}
        <p class="qv-stock" class:out={!stock}>{stock ? 'In stock' : 'Out of stock'}</p>
      {/if}

      {#if colors.length}
        <div class="qv-colors">
          <span class="qv-label">Colour: <strong>{selectedColor}</strong></span>
          <div class="qv-swatches">
            {#each colors as c}
              <button class="qv-swatch" class:qv-swatch-on={c === selectedColor}
                      style="background:{colorToCss(c)}" title={c} aria-label={c}
                      on:click={() => (selectedColor = c)}></button>
            {/each}
          </div>
        </div>
      {/if}

      {#if description}<p class="qv-desc">{description}</p>{/if}

      {#if url}
        <a class="qv-cta" href={url} target="_blank" rel="noopener noreferrer" style="background:{accent}">View product →</a>
      {/if}
    </div>
  </div>
{/if}

<style>
  .qv-overlay  { position:fixed; inset:0; background:#0008; z-index:400; }
  .qv          { position:fixed; top:50%; left:50%; transform:translate(-50%,-50%); z-index:401;
                 width:min(860px, calc(100vw - 32px)); max-height:calc(100vh - 32px); overflow-y:auto;
                 background:#fff; border-radius:14px; display:grid; grid-template-columns:1fr 1fr; gap:24px; padding:24px; }
  .qv-close    { position:absolute; top:12px; right:12px; width:30px; height:30px; border:none; border-radius:8px;
                 background:#f3f4f6; cursor:pointer; font-size:14px; z-index:1; }
  .qv-main     { position:relative; aspect-ratio:1; background:#f8f8f8; border-radius:10px; overflow:hidden; }
  .qv-main img { width:100%; height:100%; object-fit:contain; padding:12px; }
  .qv-placeholder { display:flex; align-items:center; justify-content:center; height:100%; font-size:56px; }
  .qv-nav      { position:absolute; top:50%; transform:translateY(-50%); width:34px; height:34px; border:none;
                 border-radius:50%; background:#fffc; font-size:22px; cursor:pointer; box-shadow:0 1px 4px #0002; }
  .qv-prev     { left:8px; }
  .qv-next     { right:8px; }
  .qv-thumbs   { display:flex; gap:6px; margin-top:8px; overflow-x:auto; }
  .qv-thumb    { flex:none; width:52px; height:52px; padding:2px; border:2px solid transparent; border-radius:6px;
                 background:#f8f8f8; cursor:pointer; }
  .qv-thumb img { width:100%; height:100%; object-fit:contain; }
  .qv-thumb-on { border-color:var(--accent); }
  .qv-info     { display:flex; flex-direction:column; gap:8px; min-width:0; }
  .qv-badge    { align-self:flex-start; background:var(--accent); color:#fff; font-size:10px; font-weight:600;
                 padding:3px 7px; border-radius:4px; text-transform:uppercase; letter-spacing:0.04em; }
  .qv-sub      { margin:0; font-size:12px; color:#6b7280; }
  .qv-title    { margin:0; font-size:20px; line-height:1.3; color:#111; padding-right:28px; }
  .qv-price    { margin:0; font-size:20px; font-weight:700; color:var(--accent); }
  .qv-stock    { margin:0; font-size:12px; color:#16a34a; }
  .qv-stock.out { color:#dc2626; }
  .qv-label    { font-size:12px; color:#374151; }
  .qv-swatches { display:flex; flex-wrap:wrap; gap:6px; margin-top:6px; }
  .qv-swatch   { width:24px; height:24px; border-radius:50%; border:2px solid #fff; box-shadow:0 0 0 1px #d1d5db; cursor:pointer; }
  .qv-swatch-on { box-shadow:0 0 0 2px var(--accent); }
  .qv-desc     { margin:4px 0 0; font-size:13px; line-height:1.6; color:#374151; white-space:pre-line;
                 max-height:220px; overflow-y:auto; }
  .qv-cta      { margin-top:auto; display:block; text-align:center; padding:12px; border-radius:8px; color:#fff;
                 font-size:14px; font-weight:600; text-decoration:none; }
  @media (max-width:700px) {
    .qv { grid-template-columns:1fr; gap:16px; padding:16px; }
  }
</style>
