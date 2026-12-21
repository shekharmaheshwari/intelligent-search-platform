<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import type { Section } from '../../lib/layout/schema.js';
  import SuggestionList from '../renderer/SuggestionList.svelte';
  import HeaderLinks from './parts/HeaderLinks.svelte';
  import HeaderIcons from './parts/HeaderIcons.svelte';
  import { linksFrom, safeHref } from '../../lib/helpers/linkHelper.js';
  import { safeImage } from '../../lib/helpers/themeHelper.js';
  import { ACCEPTED_IMAGE_TYPES } from '../../lib/helpers/imageUpload.js';
  import { imageQuery, showSugg } from '../../lib/stores/searchStore.js';
  import { dragOver, preparingImage, queryText, searchDestination, suggFrom } from '../../lib/stores/searchBoxStore.js';
  import { pageView } from '../../lib/stores/pageViewStore.js';
  import {
    attachImage, closeSuggSoon, onDragLeave, onDragOver, onDrop, onPaste, onQueryInput, onSearch, onSearchKeydown,
    pickSuggestion, removeImage,
  } from '../../lib/controller/searchBoxController.js';

  export let section: Section;

  let navFileEl: HTMLInputElement;

  $: c = section.content;
  $: s = section.style.settings;
  $: brand    = (c.logo_text as string) || '';
  $: logoSrc  = safeImage(c.logo_image);
  $: showLogo = s.show_logo !== false;
  $: showText = s.show_logo_text !== false;
  $: search   = (s.search as string | undefined) ?? 'box';
  $: variant  = section.style.variant;
  $: links    = variant === 'minimal' ? [] : linksFrom(c.links);
  $: cartUrl  = safeHref(c.cart_url);
  // search = "icon": the box opens from an icon (and stays open while a query is set).
  let searchOpen = false;
  $: showBox  = search === 'box' || (search === 'icon' && (searchOpen || !!$queryText));
</script>

<nav class="nav isp-header isp-header--{variant}" class:centered={variant === 'logo-center'} class:static={s.sticky === false}>
  <span class="nav-logo isp-header__logo">
    {#if logoSrc && showLogo}<img class="logo-img" src={logoSrc} alt={showText ? '' : brand} />{/if}
    {#if showText}<span>{brand}</span>{/if}
  </span>
  <HeaderLinks {links} />
  {#if showBox}
    <!-- action/name: before the page hydrates, a plain GET still lands on the right search page. -->
    <form class="nav-search isp-header__search" class:drag-over={$dragOver} on:submit={onSearch} role="search"
          action={$searchDestination || undefined} method="get"
          on:dragover={onDragOver} on:dragleave={onDragLeave} on:drop={onDrop}>
      {#if $imageQuery}
        <span class="img-chip nav-chip" title={$imageQuery.name}>
          <img src={$imageQuery.dataUrl} alt="Search photo" />
          <button type="button" class="img-chip-x" on:click={removeImage} aria-label="Remove photo">✕</button>
        </span>
      {/if}
      <input type="search" name="q" placeholder={$imageQuery ? 'Refine the photo…' : 'Search…'} aria-label="Search"
             bind:value={$queryText}
             on:input={() => onQueryInput('nav')}
             on:keydown={onSearchKeydown}
             on:paste={onPaste}
             on:blur={closeSuggSoon}
             autocomplete="off" aria-autocomplete="list" aria-controls="nav-suggestions"
             aria-expanded={$showSugg && $suggFrom === 'nav'} />
      {#if $pageView?.canImage}
        <button type="button" class="nav-camera" on:click={() => navFileEl.click()}
                disabled={$preparingImage} title="Search with a photo" aria-label="Search with a photo">
          {$preparingImage ? '…' : '📷'}
        </button>
        <input bind:this={navFileEl} type="file" accept={ACCEPTED_IMAGE_TYPES.join(',')} hidden
               on:change={e => attachImage(e.currentTarget.files?.[0], navFileEl)} />
      {/if}
      <button type="submit" aria-label="Search">→</button>
      {#if $showSugg && $suggFrom === 'nav'}
        <SuggestionList id="nav-suggestions" align="right" on:pick={e => pickSuggestion(e.detail)} />
      {/if}
    </form>
  {:else}
    <span class="grow"></span>
  {/if}
  <HeaderIcons searchIcon={search === 'icon'} {searchOpen} {cartUrl} on:search={() => (searchOpen = !searchOpen)} />
</nav>

<style>
  .nav        { position:sticky; top:0; z-index:200; display:flex; align-items:center; gap:24px; padding:14px max(var(--side-pad), 16px);
                background:color-mix(in srgb, var(--nav-bg) 90%, transparent); backdrop-filter:saturate(1.6) blur(12px);
                color:var(--nav-fg); border-bottom:1px solid var(--nav-border); }
  .nav-logo   { display:flex; align-items:center; gap:10px; min-width:0; font-size:18px; font-weight:800; letter-spacing:-0.02em;
                color:var(--nav-logo); white-space:nowrap; }
  .nav-search { position:relative; display:flex; flex:1; max-width:380px; margin-left:auto; background:color-mix(in srgb, var(--nav-fg) 8%, var(--nav-bg));
                border:1px solid transparent; border-radius:var(--btn-radius); transition:border-color 0.15s, background 0.15s; }
  .nav-search:focus-within { background:color-mix(in srgb, var(--nav-fg) 4%, var(--nav-bg)); border-color:color-mix(in srgb, var(--nav-fg) 35%, var(--nav-bg)); }
  .nav-search input  { flex:1; min-width:0; padding:8px 4px 8px 16px; border:none; background:none; font-size:13px; outline:none; color:var(--nav-fg); }
  .nav-search input::placeholder { color:var(--nav-fg); opacity:0.55; }
  .nav-search button { padding:8px 14px; background:none; border:none; color:var(--nav-fg); opacity:0.7; cursor:pointer; font-size:14px; }
  .nav-search button:hover { opacity:1; }
  .nav-search .nav-camera { padding:8px 6px; }
  .nav-search .nav-chip { width:26px; height:26px; margin:auto 0 auto 6px; }
  .nav-search .nav-chip .img-chip-x { padding:0; opacity:1; color:#fff; font-size:9px; }
  .nav-search.drag-over { border-color:var(--accent); }
  .static     { position:relative; }
  .grow       { flex:1; }
  /* logo-center: links on the left, logo in the middle, search and icons on the right. */
  .centered .nav-logo { position:absolute; left:50%; transform:translateX(-50%); }
  .logo-img   { display:block; height:var(--logo-h); width:auto; max-width:220px; object-fit:contain; }
  .drag-over    { outline:2px dashed var(--accent); outline-offset:6px; }
  .nav-search input::-webkit-search-cancel-button { -webkit-appearance:none; display:none; }  /* we draw our own ✕ */
  .img-chip     { position:relative; flex:none; width:34px; height:34px; }
  .img-chip img { width:100%; height:100%; object-fit:cover; border-radius:8px; }
  .img-chip-x   { position:absolute; top:-6px; right:-6px; width:16px; height:16px; border:none; border-radius:50%;
                  background:var(--text); color:#fff; font-size:9px; cursor:pointer; line-height:16px; padding:0; }

  @media (max-width:600px) {
    .nav           { padding:12px 16px; gap:12px; }
    .nav-logo      { font-size:16px; flex-shrink:0; }
    /* No room beside the logo and search on a phone; links stay on wider screens. */
    .nav :global(.isp-header__links) { display:none; }
    .logo-img      { max-height:min(var(--logo-h), 36px); max-width:130px; }
  }
</style>
