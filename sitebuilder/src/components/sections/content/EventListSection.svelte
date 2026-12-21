<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  event-list: title, items [{date, title, text, link}], view_all {label, url}; variants numbered | cards.
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import Block from '../parts/Block.svelte';
  import { href, items, str } from '../parts/content.js';
  export let section: Section;
  $: list = items(section.content.items, 12);
  $: all = (section.content.view_all ?? {}) as Record<string, unknown>;
</script>

{#if list.length}
  <Block {section} name="isp-event-list" title={str(section.content.title, 120)}>
    <ol class="events" class:cards={section.style.variant === 'cards'}>
      {#each list as e, i}
        <li class="isp-event-list__item">
          {#if section.style.variant === 'numbered'}<span class="n" aria-hidden="true">{String(i + 1).padStart(2, '0')}</span>{/if}
          <div>
            {#if str(e.date)}<p class="date">{str(e.date, 60)}</p>{/if}
            {#if href(e.link)}<a class="title" href={href(e.link)}>{str(e.title, 120)}</a>
            {:else}<span class="title">{str(e.title, 120)}</span>{/if}
            {#if str(e.text)}<p class="text">{str(e.text, 300)}</p>{/if}
          </div>
        </li>
      {/each}
    </ol>
    {#if href(all.url)}<a class="all" href={href(all.url)}>{str(all.label, 40) || 'View all'} →</a>{/if}
  </Block>
{/if}

<style>
  .events { display:flex; flex-direction:column; margin:0; padding:0; list-style:none; }
  li      { display:flex; gap:18px; padding:16px 0; border-top:1px solid var(--border); }
  .n      { font-family:var(--font-heading, inherit); font-size:28px; font-weight:800; color:var(--accent); min-width:44px; }
  .date   { margin:0 0 2px; font-size:12px; font-weight:700; text-transform:uppercase; letter-spacing:0.06em; color:var(--text-muted); }
  .title  { font-size:17px; font-weight:700; color:var(--text); text-decoration:none; }
  a.title:hover { text-decoration:underline; }
  .text   { margin:4px 0 0; font-size:14px; color:var(--text-muted); }
  .cards  { display:grid; grid-template-columns:repeat(auto-fit, minmax(240px, 1fr)); gap:var(--gap); }
  .cards li { padding:18px; border:1px solid var(--border); border-radius:var(--radius-card); background:var(--surface); }
  .all    { display:inline-block; margin-top:14px; font-weight:600; color:var(--accent); text-decoration:none; }
</style>
