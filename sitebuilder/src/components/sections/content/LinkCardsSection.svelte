<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  link-cards: "pathway" tiles. title, cards [{image, title, text, link}]; variants grid-2 | grid-4; settings image_ratio.
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import Block from '../parts/Block.svelte';
  import { href, img, items, ratio, str } from '../parts/content.js';
  export let section: Section;
  $: cards = items(section.content.cards, 12);
  $: cols = section.style.variant === 'grid-2' ? 2 : 4;
</script>

{#if cards.length}
  <Block {section} name="isp-link-cards" title={str(section.content.title, 120)}>
    <ul class="cards" style="--cols:{cols}; --ratio:{ratio(section.style.settings.image_ratio, 'square')}">
      {#each cards as c}
        <li>
          <svelte:element this={href(c.link) ? 'a' : 'div'} class="tile isp-link-cards__card" href={href(c.link) || undefined}>
            {#if img(c.image)}<img src={img(c.image)} alt="" loading="lazy" />{/if}
            <span class="title">{str(c.title, 80)}</span>
            {#if str(c.text)}<span class="text">{str(c.text, 200)}</span>{/if}
          </svelte:element>
        </li>
      {/each}
    </ul>
  </Block>
{/if}

<style>
  .cards { display:grid; grid-template-columns:repeat(var(--cols), minmax(0, 1fr)); gap:var(--gap); margin:0; padding:0; list-style:none; }
  .tile  { display:flex; flex-direction:column; gap:6px; height:100%; color:var(--text); text-decoration:none; }
  img    { display:block; width:100%; aspect-ratio:var(--ratio); object-fit:cover; border-radius:var(--radius-card); background:var(--surface-sunken); transition:transform 0.3s ease; }
  a.tile:hover img { transform:scale(var(--img-zoom, 1.02)); }
  .title { margin-top:4px; font-family:var(--font-heading, inherit); font-size:17px; font-weight:700; }
  a.tile:hover .title { text-decoration:underline; text-underline-offset:3px; }
  .text  { font-size:13px; color:var(--text-muted); }
  @media (max-width:900px) { .cards { grid-template-columns:repeat(2, minmax(0, 1fr)); } }
</style>
