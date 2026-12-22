<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  A banner block on the published page (and on the builder canvas): image + text + optional button.
  Classes isp-banner, isp-banner__media, __title, __text, __button can be styled with custom CSS.
-->
<script lang="ts">
  import type { BannerContent } from '../../lib/banner/banner.js';
  import { safeLink } from '../../lib/banner/banner.js';
  import { safeImage } from '../../lib/helpers/themeHelper.js';

  export let banner: BannerContent;
  /** The block's id, so the builder's preview can tell which section was clicked. */
  export let blockId = '';

  $: img  = safeImage(banner.image);
  $: href = safeLink(banner.button_url);
  $: layout = img ? banner.layout : 'text-only';
  $: external = /^https?:/.test(href);
</script>

<section class="isp-banner banner {layout} style-{banner.style}" data-isp-block={blockId || undefined}>
  {#if img}
    <img class="isp-banner__media media" src={img} alt={layout === 'background' ? '' : banner.image_alt} loading="lazy" />
  {/if}
  <div class="body">
    {#if banner.title}<h2 class="isp-banner__title title">{banner.title}</h2>{/if}
    {#if banner.text}<p class="isp-banner__text text">{banner.text}</p>{/if}
    {#if banner.button_label && href}
      <a class="isp-banner__button button" {href} {...external ? { target: '_blank', rel: 'noopener' } : {}}>{banner.button_label}</a>
    {/if}
  </div>
</section>

<style>
  .banner        { display: grid; grid-template-columns: 1fr 1fr; align-items: center; gap: 32px; overflow: hidden;
                   margin: 16px auto; max-width: var(--content-max, 1200px); border-radius: var(--radius-card, 14px);
                   padding: 32px; font-family: var(--font, inherit); box-sizing: border-box; width: calc(100% - 2 * var(--side-pad, 24px)); }
  .style-light   { background: var(--surface, #fff); color: var(--text, #111827); border: 1px solid var(--border, #e5e7eb); }
  .style-accent  { background: var(--accent, #6366f1); color: var(--on-accent, #fff); }
  .style-dark    { background: #111827; color: #f9fafb; }
  .image-right .media { order: 2; }
  .media         { width: 100%; height: 100%; max-height: 380px; object-fit: cover; border-radius: calc(var(--radius-card, 14px) - 4px); }
  .text-only     { grid-template-columns: 1fr; text-align: center; }
  .text-only .body { max-width: 640px; margin: 0 auto; }
  .background    { position: relative; grid-template-columns: 1fr; min-height: 320px; color: #fff; text-align: center;
                   background: #111827; border: none; }
  .background .media { position: absolute; inset: 0; max-height: none; border-radius: 0; }
  .background::after { content: ''; position: absolute; inset: 0; background: rgba(0, 0, 0, .45); }
  .background .body { position: relative; z-index: 1; max-width: 680px; margin: 0 auto; }
  .body          { display: flex; flex-direction: column; gap: 12px; }
  .text-only .body, .background .body { align-items: center; }
  .title         { margin: 0; font-size: clamp(1.5rem, 3vw, 2.25rem); line-height: 1.15; font-family: var(--font-heading, inherit); }
  .text          { margin: 0; font-size: 1.05rem; line-height: 1.6; opacity: .9; white-space: pre-line; }
  .button        { align-self: flex-start; padding: 11px 22px; border-radius: var(--btn-radius, 999px); font-weight: 600;
                   text-decoration: none; background: var(--accent, #6366f1); color: var(--on-accent, #fff); }
  .text-only .button, .background .button { align-self: center; }
  .style-accent .button { background: var(--on-accent, #fff); color: var(--accent, #6366f1); }
  .style-dark .button, .background .button { background: #fff; color: #111827; }
  @media (max-width: 720px) {
    .banner      { grid-template-columns: 1fr; padding: 22px; gap: 18px; }
    .image-right .media { order: 0; }
    .media       { max-height: 240px; }
  }
</style>
