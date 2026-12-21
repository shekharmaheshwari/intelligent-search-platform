<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Header navigation links (content.links). Scrolls sideways on small screens.
-->
<script lang="ts">
  import type { SectionLink } from '../../../lib/helpers/linkHelper.js';
  export let links: SectionLink[] = [];
</script>

{#if links.length}
  <ul class="links isp-header__links">
    {#each links as l}
      <li>{#if l.url}<a href={l.url}>{l.label}</a>{:else}<span>{l.label}</span>{/if}</li>
    {/each}
  </ul>
{/if}

<style>
  .links { display:flex; align-items:center; gap:22px; margin:0; padding:0; list-style:none; min-width:0;
           overflow-x:auto; scrollbar-width:none; }
  .links::-webkit-scrollbar { display:none; }
  a, span { display:block; padding:4px 0; color:var(--nav-fg); font-size:14px; font-weight:500; text-decoration:none;
            white-space:nowrap; opacity:0.85; }
  a:hover, a:focus-visible { opacity:1; text-decoration:underline; text-underline-offset:4px; }
  @media (max-width:600px) { .links { gap:16px; } a, span { font-size:13px; } }
</style>
