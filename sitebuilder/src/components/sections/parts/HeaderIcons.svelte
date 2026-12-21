<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Header icons: a search button (settings.search = "icon") and a cart link
  (content.cart_url). Emits `search` when the search icon is pressed.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  export let searchIcon = false;
  export let searchOpen = false;
  export let cartUrl = '';

  const dispatch = createEventDispatcher<{ search: void }>();
</script>

{#if searchIcon || cartUrl}
  <div class="icons isp-header__icons">
    {#if searchIcon}
      <button type="button" class="icon" aria-label={searchOpen ? 'Close search' : 'Search'} aria-expanded={searchOpen}
              on:click={() => dispatch('search')}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
      </button>
    {/if}
    {#if cartUrl}
      <a class="icon" href={cartUrl} aria-label="Cart">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 4h2l2.4 11h10.2L20 8H6.2" /><circle cx="9" cy="19.5" r="1.3" /><circle cx="17" cy="19.5" r="1.3" /></svg>
      </a>
    {/if}
  </div>
{/if}

<style>
  .icons { display:flex; align-items:center; gap:4px; flex:none; }
  .icon  { display:inline-flex; align-items:center; justify-content:center; width:38px; height:38px; padding:0; border:none;
           border-radius:50%; background:none; color:var(--nav-fg); cursor:pointer; }
  .icon:hover, .icon:focus-visible { background:color-mix(in srgb, var(--nav-fg) 10%, transparent); }
  svg    { width:20px; height:20px; fill:none; stroke:currentColor; stroke-width:1.8; stroke-linecap:round; stroke-linejoin:round; }
</style>
