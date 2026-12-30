<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The search page's header on the product page: the announcement bar, logo and
  store name, header links, the search box (searching goes back to the search
  page) and the cart. In the builder preview (inert) links and search go nowhere.
-->
<script lang="ts">
  import NavLinks from '../NavLinks.svelte';
  import CartIcon from '../CartIcon.svelte';
  import { safeImage } from '../../../lib/helpers/themeHelper.js';
  import type { PageConfig } from '../../../lib/types.js';

  export let config: PageConfig;
  /** The search page the store name and searches go to. */
  export let homeHref: string;
  export let cart = false;
  export let inert = false;

  $: theme = config.theme;
  $: brand = config.logo_text || config.page_title;
  $: logoSrc = safeImage(theme.logo_image);
  $: action = homeHref.split('?')[0];
</script>

{#if theme.announcement.trim()}
  <div class="announce" role="note">{theme.announcement}</div>
{/if}
<nav class="nav isp-nav" aria-label="Store">
  <a class="nav-logo" href={inert ? '#' : homeHref}>
    {#if logoSrc && theme.show_logo}<img class="logo-img" src={logoSrc} alt={theme.show_logo_text ? '' : brand} />{/if}
    {#if theme.show_logo_text}<span>{brand}</span>{/if}
  </a>
  <NavLinks links={inert ? [] : config.nav_links} />
  {#if theme.nav_search}
    <form class="nav-search" role="search" method="get" action={action}
          on:submit={e => { if (inert) e.preventDefault(); }}>
      <input type="search" name="q" placeholder="Search…" aria-label="Search" autocomplete="off" />
      <button type="submit" aria-label="Search">→</button>
    </form>
  {/if}
  {#if cart}<CartIcon />{/if}
</nav>

<style>
  .announce { padding: 9px max(var(--side-pad), 16px); background: var(--announce-bg); color: var(--announce-fg);
              font-size: 13px; font-weight: 500; text-align: center; line-height: 1.4; }
  .nav { position: sticky; top: 0; z-index: 200; display: flex; align-items: center; gap: 24px; padding: 14px max(var(--side-pad), 16px);
         background: color-mix(in srgb, var(--nav-bg) 90%, transparent); backdrop-filter: saturate(1.6) blur(12px);
         color: var(--nav-fg); border-bottom: 1px solid var(--nav-border); }
  .nav-logo { display: flex; align-items: center; gap: 10px; min-width: 0; font-size: 18px; font-weight: 800; letter-spacing: -0.02em;
              color: var(--nav-logo); white-space: nowrap; text-decoration: none; }
  .logo-img { display: block; height: var(--logo-h); width: auto; max-width: 220px; object-fit: contain; }
  .nav > :global(.cart) { margin-left: auto; }
  .nav-search + :global(.cart) { margin-left: 4px; }
  .nav-search { position: relative; display: flex; flex: 1; max-width: 380px; margin-left: auto;
                background: color-mix(in srgb, var(--nav-fg) 8%, var(--nav-bg));
                border: 1px solid transparent; border-radius: var(--btn-radius); transition: border-color 0.15s, background 0.15s; }
  .nav-search:focus-within { background: color-mix(in srgb, var(--nav-fg) 4%, var(--nav-bg)); border-color: color-mix(in srgb, var(--nav-fg) 35%, var(--nav-bg)); }
  .nav-search input { flex: 1; min-width: 0; padding: 8px 4px 8px 16px; border: none; background: none; font-size: 13px; outline: none; color: var(--nav-fg); }
  .nav-search input::placeholder { color: var(--nav-fg); opacity: 0.55; }
  .nav-search button { padding: 8px 14px; background: none; border: none; color: var(--nav-fg); opacity: 0.7; cursor: pointer; font-size: 14px; }
  .nav-search button:hover { opacity: 1; }
  @media (max-width: 600px) {
    .nav { padding: 12px 16px; gap: 12px; }
    .nav-logo { font-size: 16px; }
    .logo-img { max-height: min(var(--logo-h), 36px); max-width: 130px; }
  }
</style>
