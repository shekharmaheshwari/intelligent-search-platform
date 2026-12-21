<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The hero's search box: query, suggestions, photo search and mode toggle.
  Shared by the hero variants.
-->
<script lang="ts">
  import SuggestionList from '../../renderer/SuggestionList.svelte';
  import { ACCEPTED_IMAGE_TYPES } from '../../../lib/helpers/imageUpload.js';
  import { imageQuery, mode, showSugg } from '../../../lib/stores/searchStore.js';
  import { dragOver, imageError, preparingImage, queryText, suggFrom } from '../../../lib/stores/searchBoxStore.js';
  import { pageView } from '../../../lib/stores/pageViewStore.js';
  import { setMode } from '../../../lib/controller/searchController.js';
  import {
    attachImage, clearSearch, closeSuggSoon, onDragLeave, onDragOver, onDrop, onPaste, onQueryInput, onSearch,
    onSearchKeydown, pickSuggestion, removeImage,
  } from '../../../lib/controller/searchBoxController.js';
  import type { SearchMode } from '../../../lib/types.js';

  /** Shown in the placeholder ("Search <page title>…"). */
  export let pageTitle = '';
  /** 'start' lines the box up with left-aligned hero text. */
  export let align: 'center' | 'start' = 'center';

  const MODES: { value: SearchMode; label: string; tip: string }[] = [
    { value: 'hybrid',   label: 'Hybrid',   tip: 'Keyword + meaning combined' },
    { value: 'semantic', label: 'Semantic', tip: 'Meaning-based search' },
    { value: 'lexical',  label: 'Keyword',  tip: 'Exact keyword matching' },
  ];

  let fileEl: HTMLInputElement;
</script>

<div class="search-wrap" class:drag-over={$dragOver} class:start={align === 'start'}
     on:dragover={onDragOver} on:dragleave={onDragLeave} on:drop={onDrop}
     role="search">
  <form class="search-form" on:submit={onSearch}>
    <div class="search-field">
      {#if $imageQuery}
        <span class="img-chip" title={$imageQuery.name}>
          <img src={$imageQuery.dataUrl} alt="Search photo" />
          <button type="button" class="img-chip-x" on:click={removeImage} aria-label="Remove photo">✕</button>
        </span>
      {/if}
      <input class="search-input" type="search"
             placeholder={$imageQuery ? 'Add words to refine the photo…' : `Search ${pageTitle}…`}
             aria-label="Search"
             bind:value={$queryText}
             on:input={() => onQueryInput('hero')}
             on:keydown={onSearchKeydown}
             on:paste={onPaste}
             on:blur={closeSuggSoon}
             autocomplete="off" />
      {#if $queryText}
        <button type="button" class="icon-btn" on:click={clearSearch} aria-label="Clear search">✕</button>
      {/if}
      {#if $pageView?.canImage}
        <button type="button" class="icon-btn" on:click={() => fileEl.click()}
                disabled={$preparingImage} title="Search with a photo" aria-label="Search with a photo">
          {$preparingImage ? '…' : '📷'}
        </button>
        <input bind:this={fileEl} type="file" accept={ACCEPTED_IMAGE_TYPES.join(',')} hidden
               on:change={e => attachImage(e.currentTarget.files?.[0], fileEl)} />
      {/if}
    </div>
    <button class="search-btn" type="submit">Search</button>
  </form>
  {#if $showSugg && $suggFrom === 'hero'}
    <SuggestionList id="hero-suggestions" on:pick={e => pickSuggestion(e.detail)} />
  {/if}
</div>
{#if $imageError}<p class="img-error" class:start={align === 'start'}>{$imageError}</p>{/if}
{#if $pageView?.feat.show_mode_toggle && !$imageQuery}
  <div class="mode-toggle" class:start={align === 'start'} role="radiogroup" aria-label="Search mode">
    {#each MODES as m}
      <button role="radio" aria-checked={$mode === m.value} title={m.tip}
              class:mode-on={$mode === m.value} on:click={() => setMode(m.value)}>{m.label}</button>
    {/each}
  </div>
{/if}

<style>
  .search-wrap  { position:relative; max-width:640px; margin:0 auto; border-radius:var(--btn-radius); }
  .drag-over    { outline:2px dashed var(--accent); outline-offset:6px; }
  .search-form  { display:flex; align-items:center; gap:6px; padding:6px; background:var(--surface);
                  border:1px solid var(--border); border-radius:var(--btn-radius); box-shadow:0 4px 16px #1118270a;
                  transition:border-color 0.15s, box-shadow 0.15s; }
  .search-form:focus-within { border-color:var(--accent); box-shadow:0 0 0 4px color-mix(in srgb, var(--accent) 15%, transparent); }
  .search-field { flex:1; min-width:0; display:flex; align-items:center; gap:4px; padding:0 4px 0 14px; }
  .search-input::-webkit-search-cancel-button { -webkit-appearance:none; display:none; }  /* we draw our own ✕ */
  .search-input { flex:1; min-width:0; padding:10px 4px; border:none; font-size:15px; outline:none; background:none; color:var(--text); }
  .icon-btn     { flex:none; width:34px; height:34px; border:none; border-radius:50%; background:none;
                  color:var(--text-muted); font-size:14px; cursor:pointer; }
  .icon-btn:hover { background:var(--surface-sunken); color:var(--text); }
  .search-btn   { flex:none; padding:11px 26px; border:none; background:var(--accent); color:var(--on-accent); font-size:14px; font-weight:600;
                  border-radius:var(--btn-radius); cursor:pointer; transition:filter 0.15s; }
  .search-btn:hover { filter:brightness(1.08); }
  .img-chip     { position:relative; flex:none; width:34px; height:34px; }
  .img-chip img { width:100%; height:100%; object-fit:cover; border-radius:8px; }
  .img-chip-x   { position:absolute; top:-6px; right:-6px; width:16px; height:16px; border:none; border-radius:50%;
                  background:var(--text); color:#fff; font-size:9px; cursor:pointer; line-height:16px; padding:0; }
  .img-error    { max-width:640px; margin:10px auto 0; font-size:13px; color:#b91c1c; text-align:center; }

  .mode-toggle  { display:flex; justify-content:center; gap:6px; margin-top:16px; }
  .mode-toggle button { padding:6px 14px; border:1px solid var(--border); border-radius:var(--btn-radius); background:var(--surface);
                        font-size:12px; font-weight:500; color:var(--text-muted); cursor:pointer; }
  .mode-toggle button:hover { color:var(--text); }
  .mode-toggle .mode-on, .mode-toggle .mode-on:hover { background:var(--accent); border-color:var(--accent); color:var(--on-accent); }

  .start        { margin-left:0; justify-content:flex-start; text-align:left; }

  @media (max-width:600px) {
    .search-btn    { padding:11px 16px; }
  }
</style>
