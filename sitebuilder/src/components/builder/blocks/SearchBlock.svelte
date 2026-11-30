<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import type { ThemeConfig } from '../../../lib/types.js';
  import { defaultTheme } from '../../../lib/types.js';
  import { themeStyle, safeImage } from '../../../lib/helpers/themeHelper.js';

  export let accent_color: string;
  export let theme:        ThemeConfig = defaultTheme();

  $: img  = theme.hero_style === 'image' ? safeImage(theme.hero_image) : '';
  $: kind = img ? 'image' : theme.hero_style === 'image' ? 'gradient' : theme.hero_style === 'custom' ? 'accent' : theme.hero_style;
</script>

<div class="block-preview search-preview hero-{kind}" style={themeStyle(theme, accent_color)}>
  {#if img}<img class="bg" src={img} alt="" />{/if}
  {#if theme.hero_title.trim()}<p class="title">{theme.hero_title}</p>{/if}
  {#if theme.hero_subtitle.trim()}<p class="sub">{theme.hero_subtitle}</p>{/if}
  <div class="search-bar">
    <span class="placeholder">Search products…</span>
    <span class="btn">Search</span>
  </div>
</div>

<style>
  .search-preview { position: relative; isolation: isolate; overflow: hidden; padding: 20px; border-radius: 6px;
                    font-family: var(--font); text-align: center; }
  .hero-gradient { background: linear-gradient(180deg, color-mix(in srgb, var(--accent) 7%, var(--surface)), var(--surface)); }
  .hero-plain    { background: var(--surface); }
  .hero-accent   { background: var(--hero-bg); }
  .hero-image    { background: #111; padding: 28px 20px; }
  .bg            { position: absolute; inset: 0; z-index: -2; width: 100%; height: 100%; object-fit: cover; }
  .hero-image::before { content: ''; position: absolute; inset: 0; z-index: -1; background: #00000066; }
  .title { margin: 0 0 2px; font-size: 18px; font-weight: 800; color: var(--text); }
  .sub   { margin: 0 0 4px; font-size: 12px; color: var(--text-muted); }
  .hero-accent .title, .hero-accent .sub { color: var(--hero-fg); }
  .hero-image .title, .hero-image .sub   { color: #fff; }
  .search-bar {
    display: flex; align-items: center; gap: 10px; max-width: 480px; margin: 10px auto 0; text-align: left;
    padding: 5px 5px 5px 16px; background: var(--surface); border: 1px solid var(--border);
    border-radius: var(--btn-radius); font-size: 13px; color: var(--text-muted);
  }
  .placeholder { flex: 1; }
  .btn { padding: 6px 16px; border-radius: var(--btn-radius); background: var(--accent); color: var(--on-accent);
         font-weight: 600; font-size: 12px; }
</style>
