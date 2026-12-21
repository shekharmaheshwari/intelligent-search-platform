<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  info-strip: hours, address, phone… items [{icon, label, value, link}]; variants inline | cards.
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import Block from '../parts/Block.svelte';
  import { href, items, str } from '../parts/content.js';
  export let section: Section;
  $: list = items(section.content.items, 8);
</script>

{#if list.length}
  <Block {section} name="isp-info-strip">
    <ul class="strip" class:cards={section.style.variant === 'cards'}>
      {#each list as it}
        <li class="isp-info-strip__item">
          {#if str(it.icon, 4)}<span class="icon" aria-hidden="true">{str(it.icon, 4)}</span>{/if}
          <span class="text">
            {#if str(it.label)}<span class="label">{str(it.label, 60)}</span>{/if}
            {#if href(it.link)}<a class="value" href={href(it.link)}>{str(it.value, 200)}</a>
            {:else}<span class="value">{str(it.value, 200)}</span>{/if}
          </span>
        </li>
      {/each}
    </ul>
  </Block>
{/if}

<style>
  .strip  { display:flex; flex-wrap:wrap; justify-content:center; gap:12px 40px; margin:0; padding:0; list-style:none; }
  li      { display:flex; align-items:center; gap:10px; }
  .icon   { font-size:20px; }
  .text   { display:flex; flex-direction:column; }
  .label  { font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:0.08em; color:var(--text-muted); }
  .value  { font-size:15px; font-weight:600; color:var(--text); text-decoration:none; }
  a.value:hover { text-decoration:underline; }
  .cards  { display:grid; grid-template-columns:repeat(auto-fit, minmax(200px, 1fr)); gap:var(--gap); }
  .cards li { padding:16px 18px; background:var(--surface); border:1px solid var(--border); border-radius:var(--radius-card); }
</style>
