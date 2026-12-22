<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  The header's links (Home, Shop, Contact …). Classes isp-nav-links and isp-nav-link can be styled with custom CSS.
  On narrow screens the row scrolls sideways.
-->
<script lang="ts">
  import { visibleLinks, type NavLink } from '../../lib/nav/navLinks.js';

  export let links: NavLink[] | undefined = [];
  $: items = visibleLinks(links);
</script>

{#if items.length}
  <ul class="isp-nav-links nav-links">
    {#each items as l}
      <li>
        {#if l.href}
          <a class="isp-nav-link nav-link" href={l.href}
             {...(/^https?:/.test(l.href) ? { rel: 'noopener' } : {})}>{l.label}</a>
        {:else}
          <span class="isp-nav-link nav-link">{l.label}</span>
        {/if}
      </li>
    {/each}
  </ul>
{/if}

<style>
  .nav-links { display:flex; align-items:center; gap:28px; margin:0 auto; padding:0 16px; list-style:none;
               min-width:0; overflow-x:auto; scrollbar-width:none; }
  .nav-links::-webkit-scrollbar { display:none; }
  .nav-link  { color:var(--nav-fg); text-decoration:none; font-size:15px; font-weight:500; white-space:nowrap; opacity:0.85; }
  a.nav-link:hover { opacity:1; text-decoration:underline; text-underline-offset:4px; }
  @media (max-width: 640px) { .nav-links { gap:18px; padding:0 8px; } .nav-link { font-size:14px; } }
</style>
