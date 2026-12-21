<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  Footer, variant "columns": columns [{title, text, links [{label, url}]}],
  social [{label, url}], legal [{label, url}], text (copyright line).
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import { linksFrom } from '../../../lib/helpers/linkHelper.js';
  import { items, str } from '../parts/content.js';
  export let section: Section;
  $: c = section.content;
  $: columns = items(c.columns, 5);
  $: social = linksFrom(c.social, 8);
  $: legal = linksFrom(c.legal, 8);
</script>

<footer class="footer isp-footer isp-footer--columns">
  <div class="inner">
    {#if columns.length}
      <div class="cols">
        {#each columns as col}
          <div class="col isp-footer__column">
            {#if str(col.title)}<h2>{str(col.title, 60)}</h2>{/if}
            {#if str(col.text)}<p>{str(col.text, 400)}</p>{/if}
            {#if linksFrom(col.links).length}
              <ul>{#each linksFrom(col.links) as l}<li>{#if l.url}<a href={l.url}>{l.label}</a>{:else}{l.label}{/if}</li>{/each}</ul>
            {/if}
          </div>
        {/each}
      </div>
    {/if}
    <div class="base">
      {#if str(c.text)}<span>{str(c.text, 300)}</span>{/if}
      {#if legal.length}<ul class="row">{#each legal as l}<li>{#if l.url}<a href={l.url}>{l.label}</a>{:else}{l.label}{/if}</li>{/each}</ul>{/if}
      {#if social.length}<ul class="row isp-footer__social">{#each social as l}<li>{#if l.url}<a href={l.url} rel="noopener">{l.label}</a>{:else}{l.label}{/if}</li>{/each}</ul>{/if}
    </div>
  </div>
</footer>

<style>
  .footer { margin-top:auto; padding:40px max(var(--side-pad), 16px) 24px; background:var(--footer-bg); color:var(--footer-fg); font-size:14px; }
  .inner  { max-width:var(--content-max); margin:0 auto; }
  .cols   { display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:28px; padding-bottom:28px;
            border-bottom:1px solid color-mix(in srgb, currentColor 20%, transparent); }
  h2      { margin:0 0 10px; font-family:var(--font-heading, inherit); font-size:13px; font-weight:700; text-transform:uppercase; letter-spacing:0.08em; }
  p       { margin:0; line-height:1.6; opacity:0.85; }
  ul      { display:flex; flex-direction:column; gap:6px; margin:0; padding:0; list-style:none; }
  a       { color:inherit; text-decoration:none; opacity:0.85; }
  a:hover { opacity:1; text-decoration:underline; }
  .base   { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:10px 24px; padding-top:18px; font-size:13px; }
  .row    { flex-direction:row; flex-wrap:wrap; gap:16px; }
</style>
