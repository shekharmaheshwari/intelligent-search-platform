<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /** Typeahead dropdown shared by the header search and the main search bar. */
  import { createEventDispatcher } from 'svelte';
  import { suggestions, activeSuggIdx } from '../../lib/stores/searchStore.js';
  import type { Suggestion } from '../../lib/types.js';

  /** 'right' anchors the list to the input's right edge (header search). */
  export let align: 'stretch' | 'right' = 'stretch';
  export let id = 'search-suggestions';

  const dispatch = createEventDispatcher<{ pick: Suggestion }>();
</script>

<ul class="suggestions" class:align-right={align === 'right'} {id} role="listbox">
  {#each $suggestions as s, i}
    <li role="presentation">
      <button
        type="button"
        role="option"
        aria-selected={i === $activeSuggIdx}
        class="sug-item"
        class:sug-active={i === $activeSuggIdx}
        tabindex="-1"
        on:mousedown|preventDefault={() => dispatch('pick', s)}
        on:mouseover={() => activeSuggIdx.set(i)}
        on:focus={() => activeSuggIdx.set(i)}
      >
        <span>{s.text}</span>
        {#if s.mode === 'link'}<span class="sug-link">Go to page ↗</span>{/if}
      </button>
    </li>
  {/each}
</ul>

<style>
  .suggestions  { position:absolute; top:100%; left:0; right:0; margin:8px 0 0;
                  background:var(--surface, #fff); border:1px solid var(--border, #e5e7eb); border-radius:16px;
                  box-shadow:0 12px 32px #1118271a, 0 2px 6px #1118270d; list-style:none; padding:6px; z-index:100;
                  font-weight:400; letter-spacing:normal; text-align:left; }
  .align-right  { left:auto; width:max(100%, 340px); max-width:calc(100vw - 32px); }
  .sug-item     { width:100%; text-align:left; padding:10px 14px; background:none; border:none; border-radius:10px;
                  font:inherit; font-size:14px; color:var(--text, #111); cursor:pointer;
                  display:flex; justify-content:space-between; gap:12px; }
  .sug-item:hover, .sug-active { background:color-mix(in srgb, var(--accent) 9%, transparent); color:var(--accent); }
  .sug-link     { font-size:11px; color:var(--text-muted, #6b7280); flex:none; }
</style>
