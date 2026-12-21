<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Hero, variants "media-right" / "media-left": text beside an image.
  content:  eyebrow, title, subtitle, image, buttons [{label, url}], chips [{label, query}], meta
  settings: background (gradient | plain | accent | custom), title_size (m | l | xl),
            count_chip (show "N products"), search (show the search box; default on)
  Stacks below 900px with the image first.
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import { safeImage } from '../../../lib/helpers/themeHelper.js';
  import { linksFrom } from '../../../lib/helpers/linkHelper.js';
  import { loading, total } from '../../../lib/stores/searchStore.js';
  import { pageView } from '../../../lib/stores/pageViewStore.js';
  import { searchFor } from '../../../lib/controller/searchBoxController.js';
  import HeroSearch from '../parts/HeroSearch.svelte';

  export let section: Section;

  type Chip = { label: string; query: string };

  $: c = section.content;
  $: s = section.style.settings;
  $: text     = (k: string) => (typeof c[k] === 'string' ? (c[k] as string).trim() : '');
  $: imageSrc = safeImage(c.image);
  $: buttons  = linksFrom(c.buttons, 3);
  $: chips    = chipsFrom(c.chips);
  $: background = ['gradient', 'plain', 'accent', 'custom'].includes(s.background as string) ? s.background as string : 'plain';
  $: size     = ['m', 'l', 'xl'].includes(s.title_size as string) ? s.title_size as string : 'l';
  $: showSearch = s.search !== false;
  $: mediaLeft  = section.style.variant === 'media-left';

  function chipsFrom(v: unknown): Chip[] {
    if (!Array.isArray(v)) return [];
    return v.map(x => typeof x === 'string' ? { label: x, query: x }
                    : { label: String(x?.label ?? '').trim(), query: String(x?.query ?? x?.label ?? '').trim() })
            .filter(x => x.label && x.query).slice(0, 12);
  }
</script>

<section class="split isp-hero isp-hero--split bg-{background === 'custom' ? 'accent' : background}"
         class:media-left={mediaLeft} class:no-media={!imageSrc}>
  <div class="text">
    {#if text('eyebrow')}<p class="eyebrow isp-hero__eyebrow">{text('eyebrow')}</p>{/if}
    {#if text('title')}<h1 class="title isp-hero__title size-{size}">{text('title')}</h1>{/if}
    {#if text('subtitle')}<p class="sub isp-hero__subtitle">{text('subtitle')}</p>{/if}

    {#if s.count_chip === true}
      <p class="count isp-hero__count" aria-live="polite">
        {$loading && !$total ? '…' : `${$total.toLocaleString('en-US')} products`}
      </p>
    {/if}

    {#if buttons.length}
      <div class="buttons isp-hero__buttons">
        {#each buttons as b, i}
          {#if b.url}<a class="btn" class:secondary={i > 0} href={b.url}>{b.label}</a>
          {:else}<span class="btn" class:secondary={i > 0}>{b.label}</span>{/if}
        {/each}
      </div>
    {/if}

    {#if showSearch}<div class="search"><HeroSearch align="start" pageTitle={$pageView?.cfg.page_title ?? ''} /></div>{/if}

    {#if chips.length}
      <ul class="chips isp-hero__chips" aria-label="Popular searches">
        {#each chips as chip}
          <li><button type="button" class="chip isp-hero__chip" on:click={() => searchFor(chip.query)}>{chip.label}</button></li>
        {/each}
      </ul>
    {/if}

    {#if text('meta')}<p class="meta isp-hero__meta">{text('meta')}</p>{/if}
  </div>
  {#if imageSrc}
    <div class="media isp-hero__media"><img src={imageSrc} alt="" /></div>
  {/if}
</section>

<style>
  .split      { position:relative; z-index:20; display:grid; grid-template-columns:minmax(0, 1fr) minmax(0, 1fr);
                align-items:center; gap:clamp(24px, 4vw, 56px); padding:clamp(28px, 5vw, 64px) max(var(--side-pad), 16px);
                border-bottom:1px solid var(--border); color:var(--text); }
  .no-media   { grid-template-columns:minmax(0, 1fr); }
  .media-left .media { order:-1; }
  .bg-gradient { background:linear-gradient(180deg, color-mix(in srgb, var(--accent) 7%, var(--surface)) 0%, var(--surface) 100%); }
  .bg-plain   { background:var(--surface); }
  .bg-accent  { background:var(--hero-bg); color:var(--hero-fg); border-bottom-color:transparent; }

  .text       { display:flex; flex-direction:column; align-items:flex-start; gap:14px; min-width:0; max-width:620px; }
  .media-left .text { justify-self:start; }
  .eyebrow    { margin:0; font-size:12px; font-weight:700; letter-spacing:0.12em; text-transform:var(--eyebrow-case, uppercase); opacity:0.8; }
  .title      { margin:0; font-family:var(--font-heading, inherit); font-weight:800; letter-spacing:-0.02em; line-height:1.05; }
  .size-m     { font-size:clamp(26px, 3.4vw, 36px); }
  .size-l     { font-size:clamp(32px, 4.6vw, 52px); }
  .size-xl    { font-size:clamp(38px, 6.2vw, 72px); }
  .sub        { margin:0; font-size:17px; line-height:1.5; opacity:0.8; }
  .count      { margin:0; padding:4px 12px; border-radius:999px; font-size:12px; font-weight:600;
                background:color-mix(in srgb, currentColor 10%, transparent); }
  .buttons    { display:flex; flex-wrap:wrap; gap:10px; }
  .btn        { display:inline-flex; align-items:center; padding:11px 22px; border:1.5px solid var(--accent); border-radius:var(--btn-radius);
                background:var(--accent); color:var(--on-accent); font-size:14px; font-weight:600; text-decoration:none; }
  .btn.secondary { background:transparent; color:inherit; border-color:currentColor; }
  a.btn:hover { filter:brightness(1.08); }
  .search     { width:100%; }
  .chips      { display:flex; flex-wrap:wrap; gap:8px; margin:0; padding:0; list-style:none; }
  .chip       { padding:6px 14px; border:1px solid var(--chip-border, currentColor); border-radius:999px;
                background:var(--chip-bg, transparent); color:var(--chip-fg, currentColor); font:inherit; font-size:13px; cursor:pointer; }
  .chip:hover, .chip:focus-visible { border-color:var(--accent); }
  .meta       { margin:0; font-size:13px; opacity:0.7; }
  .media      { aspect-ratio:4 / 3; max-height:440px; width:100%; border-radius:var(--radius-card); overflow:hidden; background:var(--surface-sunken); }
  .media img  { display:block; width:100%; height:100%; object-fit:cover; }

  @media (max-width:900px) {
    .split    { grid-template-columns:minmax(0, 1fr); }
    .media    { order:-1; max-height:300px; }
  }
</style>
