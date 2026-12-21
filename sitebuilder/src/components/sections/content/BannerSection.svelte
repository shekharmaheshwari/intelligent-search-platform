<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  banner: image, text, link; variants image (text over a picture) | text (a coloured band); settings height (s|m|l), align.
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import Block from '../parts/Block.svelte';
  import { href, img, str } from '../parts/content.js';
  export let section: Section;
  const HEIGHT: Record<string, string> = { s: '120px', m: '220px', l: '360px' };
  $: s = section.style.settings;
  $: h = HEIGHT[str(s.height)] ?? HEIGHT.m;
  $: align = str(s.align) === 'left' ? 'flex-start' : 'center';
  $: link = href(section.content.link);
  $: image = section.style.variant === 'image' ? img(section.content.image) : '';
</script>

<Block {section} name="isp-banner">
  <svelte:element this={link ? 'a' : 'div'} href={link || undefined} class="banner" class:pic={!!image}
                  style="--h:{section.style.variant === 'text' ? 'auto' : h}; --align:{align}">
    {#if image}<img src={image} alt="" loading="lazy" />{/if}
    {#if str(section.content.text)}<span class="text isp-banner__text">{str(section.content.text, 200)}</span>{/if}
  </svelte:element>
</Block>

<style>
  .banner { position:relative; display:flex; align-items:center; justify-content:var(--align); min-height:var(--h); padding:20px 28px;
            border-radius:var(--radius-card); overflow:hidden; background:var(--accent); color:var(--on-accent); text-decoration:none; }
  .pic    { background:#111; color:#fff; }
  img     { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; opacity:0.75; }
  .text   { position:relative; font-family:var(--font-heading, inherit); font-size:clamp(18px, 2.4vw, 28px); font-weight:800; }
  a.banner:hover .text { text-decoration:underline; }
</style>
