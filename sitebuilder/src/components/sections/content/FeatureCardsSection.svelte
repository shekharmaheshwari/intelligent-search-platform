<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  feature-cards: title, cards [{image, eyebrow, title, text, link, link_label}];
  variants grid-2 | grid-3 | carousel (scrolls sideways); settings image_ratio.
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import Block from '../parts/Block.svelte';
  import { href, img, items, ratio, str } from '../parts/content.js';
  export let section: Section;
  $: cards = items(section.content.cards, 12);
  $: cols = section.style.variant === 'grid-2' ? 2 : 3;
  $: aspect = ratio(section.style.settings.image_ratio);
</script>

{#if cards.length}
  <Block {section} name="isp-feature-cards" title={str(section.content.title, 120)}>
    <ul class="cards" class:carousel={section.style.variant === 'carousel'} style="--cols:{cols}; --ratio:{aspect}">
      {#each cards as c}
        <li class="card isp-feature-cards__card">
          {#if img(c.image)}<img src={img(c.image)} alt="" loading="lazy" />{/if}
          <div class="body">
            {#if str(c.eyebrow)}<p class="eyebrow">{str(c.eyebrow, 60)}</p>{/if}
            {#if str(c.title)}<h3>{str(c.title, 120)}</h3>{/if}
            {#if str(c.text)}<p class="text">{str(c.text, 400)}</p>{/if}
            {#if href(c.link)}<a class="btn" href={href(c.link)}>{str(c.link_label, 40) || 'Learn more'}</a>{/if}
          </div>
        </li>
      {/each}
    </ul>
  </Block>
{/if}

<style>
  .cards    { display:grid; grid-template-columns:repeat(var(--cols), minmax(0, 1fr)); gap:var(--gap); margin:0; padding:0; list-style:none; }
  .carousel { display:flex; overflow-x:auto; scroll-snap-type:x mandatory; padding-bottom:6px; }
  .carousel .card { flex:0 0 min(320px, 80%); scroll-snap-align:start; }
  .card     { display:flex; flex-direction:column; overflow:hidden; background:var(--surface); border:1px solid var(--card-border);
              border-radius:var(--radius-card); box-shadow:var(--card-shadow); }
  img       { display:block; width:100%; aspect-ratio:var(--ratio); object-fit:cover; background:var(--surface-sunken); }
  .body     { display:flex; flex-direction:column; gap:8px; flex:1; padding:18px; }
  .eyebrow  { margin:0; font-size:11px; font-weight:700; letter-spacing:0.1em; text-transform:var(--eyebrow-case, uppercase); color:var(--text-muted); }
  h3        { margin:0; font-family:var(--font-heading, inherit); font-size:19px; line-height:1.25; }
  .text     { margin:0; font-size:14px; line-height:1.55; color:var(--text-muted); }
  .btn      { align-self:flex-start; margin-top:auto; padding:9px 18px; border-radius:var(--btn-radius); background:var(--accent);
              color:var(--on-accent); font-size:13px; font-weight:600; text-decoration:none; }
  @media (max-width:900px) { .cards:not(.carousel) { grid-template-columns:repeat(min(var(--cols), 2), minmax(0, 1fr)); } }
  @media (max-width:600px) { .cards:not(.carousel) { grid-template-columns:minmax(0, 1fr); } }
</style>
