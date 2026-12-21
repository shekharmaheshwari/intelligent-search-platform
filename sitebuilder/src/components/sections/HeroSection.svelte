<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import type { Section } from '../../lib/layout/schema.js';
  import { safeImage } from '../../lib/helpers/themeHelper.js';
  import { pageView } from '../../lib/stores/pageViewStore.js';
  import HeroSearch from './parts/HeroSearch.svelte';

  export let section: Section;

  $: c = section.content;
  $: background = (section.style.settings.background as string | undefined) ?? 'gradient';
  $: title    = ((c.title as string) ?? '').trim();
  $: subtitle = ((c.subtitle as string) ?? '').trim();
  $: heroSrc  = background === 'image' ? safeImage(c.image) : '';
  // An image hero without an image falls back to the gradient; custom colours use the accent hero's layout.
  $: heroClass = heroSrc ? 'image' : background === 'image' ? 'gradient' : background === 'custom' ? 'accent' : background;
  $: pageTitle = $pageView?.cfg.page_title ?? '';
</script>

<div class="search-hero isp-hero hero-{heroClass}">
  {#if heroSrc}<img class="hero-bg isp-hero__media" src={heroSrc} alt="" aria-hidden="true" />{/if}
  {#if title || subtitle}
    <div class="hero-text">
      {#if title}<h1 class="hero-title isp-hero__title">{title}</h1>{/if}
      {#if subtitle}<p class="hero-sub isp-hero__subtitle">{subtitle}</p>{/if}
    </div>
  {/if}
  {#if section.style.settings.search !== false}<HeroSearch {pageTitle} />{/if}
</div>

<style>
  .search-hero  { position:relative; z-index:20; padding:40px 32px 32px; border-bottom:1px solid var(--border); }
  .hero-gradient { background:linear-gradient(180deg, color-mix(in srgb, var(--accent) 7%, var(--surface)) 0%, var(--surface) 100%); }
  .hero-plain    { background:var(--surface); }
  .hero-accent   { background:var(--hero-bg); border-bottom-color:transparent; }
  .hero-image    { padding-top:72px; padding-bottom:64px; border-bottom-color:transparent; background:#111; }
  .hero-bg       { position:absolute; inset:0; z-index:-2; width:100%; height:100%; object-fit:cover; }
  .hero-image::before { content:''; position:absolute; inset:0; z-index:-1; background:linear-gradient(180deg, #0000004d, #00000080); }
  .hero-text     { max-width:720px; margin:0 auto 22px; text-align:center; }
  .hero-title    { margin:0; font-family:var(--font-heading, inherit); font-size:clamp(26px, 4vw, 40px); font-weight:800; letter-spacing:-0.02em; line-height:1.15; color:var(--text); }
  .hero-sub      { margin:8px 0 0; font-size:16px; line-height:1.5; color:var(--text-muted); }
  .hero-accent .hero-title, .hero-accent .hero-sub { color:var(--hero-fg); }
  .hero-accent .hero-sub { opacity:0.85; }
  .hero-image .hero-title, .hero-image .hero-sub   { color:#fff; }
  .hero-image .hero-sub  { opacity:0.9; }
  @media (max-width:600px) {
    .search-hero   { padding:24px 16px; }
    .hero-image    { padding-top:40px; padding-bottom:36px; }
  }
</style>
