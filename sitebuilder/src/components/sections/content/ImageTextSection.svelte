<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  image-text: image, eyebrow, title, text (markdown), buttons [{label, url}];
  variants image-left | image-right | full-bleed (text over the image); settings image_ratio.
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import Block from '../parts/Block.svelte';
  import { img, ratio, str } from '../parts/content.js';
  import { linksFrom } from '../../../lib/helpers/linkHelper.js';
  import { renderMarkdown } from '../../../lib/helpers/markdown.js';
  export let section: Section;
  $: c = section.content;
  $: v = section.style.variant;
  $: buttons = linksFrom(c.buttons, 3);
</script>

<Block {section} name="isp-image-text">
  <div class="wrap" class:left={v === 'image-left'} class:bleed={v === 'full-bleed'} style="--ratio:{ratio(section.style.settings.image_ratio)}">
    {#if img(c.image)}<div class="media isp-image-text__media"><img src={img(c.image)} alt="" loading="lazy" /></div>{/if}
    <div class="text">
      {#if str(c.eyebrow)}<p class="eyebrow">{str(c.eyebrow, 60)}</p>{/if}
      {#if str(c.title)}<h2 class="isp-image-text__title">{str(c.title, 120)}</h2>{/if}
      <!-- renderMarkdown escapes everything and emits only a fixed set of tags. -->
      {#if str(c.text)}<div class="md">{@html renderMarkdown(c.text)}</div>{/if}
      {#if buttons.length}
        <div class="buttons">
          {#each buttons as b, i}{#if b.url}<a class="btn" class:secondary={i > 0} href={b.url}>{b.label}</a>{/if}{/each}
        </div>
      {/if}
    </div>
  </div>
</Block>

<style>
  .wrap    { display:grid; grid-template-columns:minmax(0, 1fr) minmax(0, 1fr); align-items:center; gap:clamp(20px, 4vw, 56px); }
  .left .media { order:-1; }
  .wrap:not(.left) .media { order:1; }
  .media img { display:block; width:100%; aspect-ratio:var(--ratio); object-fit:cover; border-radius:var(--radius-card); }
  .text    { display:flex; flex-direction:column; gap:12px; }
  .eyebrow { margin:0; font-size:12px; font-weight:700; letter-spacing:0.12em; text-transform:var(--eyebrow-case, uppercase); color:var(--text-muted); }
  h2       { margin:0; font-family:var(--font-heading, inherit); font-size:clamp(22px, 3vw, 34px); line-height:1.15; }
  .md      { font-size:15px; line-height:1.6; color:var(--text-muted); }
  .md :global(p) { margin:0 0 10px; }
  .md :global(a) { color:var(--accent); }
  .buttons { display:flex; flex-wrap:wrap; gap:10px; }
  .btn     { padding:10px 20px; border:1.5px solid var(--accent); border-radius:var(--btn-radius); background:var(--accent); color:var(--on-accent);
             font-size:14px; font-weight:600; text-decoration:none; }
  .btn.secondary { background:transparent; color:var(--text); border-color:currentColor; }
  .bleed   { position:relative; grid-template-columns:minmax(0, 1fr); min-height:360px; border-radius:var(--radius-card); overflow:hidden; }
  .bleed .media { position:absolute; inset:0; }
  .bleed .media img { height:100%; aspect-ratio:auto; border-radius:0; }
  .bleed .media::after { content:''; position:absolute; inset:0; background:linear-gradient(90deg, #000000a0, #00000020); }
  .bleed .text { position:relative; max-width:560px; padding:clamp(24px, 5vw, 56px); color:#fff; }
  .bleed .eyebrow, .bleed .md { color:#ffffffd9; }
  .bleed .btn.secondary { color:#fff; }
  @media (max-width:900px) {
    .wrap { grid-template-columns:minmax(0, 1fr); }
    .wrap .media { order:-1; }
  }
</style>
