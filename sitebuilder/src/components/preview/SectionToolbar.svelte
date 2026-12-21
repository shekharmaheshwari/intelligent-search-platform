<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Toolbar on the selected section in the builder preview: move it, remove it, or
  add another below. It only asks; the builder window makes the change.
-->
<script lang="ts">
  import { afterUpdate, createEventDispatcher, onMount } from 'svelte';
  import type { PageAction, SectionTools } from '../../lib/controller/pageEditController.js';

  export let id: string;
  export let tools: SectionTools;

  const dispatch = createEventDispatcher<{ action: PageAction }>();
  const HEIGHT = 40;
  let adding = false;
  let top = 0;
  let right = 0;
  let shown = false;
  let menuUp = false;       // open towards the side with more room
  let menuRoom = 0;
  let lastId = '';
  $: if (id !== lastId) { lastId = id; adding = false; }

  /** Top right of the section, kept on screen while any of it is. */
  function follow() {
    const box = document.querySelector(`[data-section="${CSS.escape(id)}"]`)?.firstElementChild?.getBoundingClientRect();
    shown = !!box && box.bottom > HEIGHT && box.top < window.innerHeight;
    if (!box) return;
    top = Math.max(8, Math.min(box.top + 8, box.bottom - HEIGHT));
    const below = window.innerHeight - top - HEIGHT;
    menuUp = below < 320 && top > below;
    menuRoom = Math.max(120, (menuUp ? top : below) - 20);
    right = Math.max(8, document.documentElement.clientWidth - box.right + 8);
  }
  function add(type: SectionTools['add'][number]['type']) { adding = false; dispatch('action', { action: 'add', type }); }

  afterUpdate(follow);
  onMount(() => {
    const size = new ResizeObserver(follow);      // images and rails load late
    size.observe(document.body);
    window.addEventListener('scroll', follow, true);
    window.addEventListener('resize', follow);
    return () => { size.disconnect(); window.removeEventListener('scroll', follow, true); window.removeEventListener('resize', follow); };
  });
</script>

<div class="tools" class:shown style="top:{top}px; right:{right}px" role="toolbar" aria-label="{tools.label} section">
  <span class="name">{tools.label}</span>
  <button aria-label="Move up" title="Move up" disabled={!tools.up} on:click={() => dispatch('action', { action: 'up' })}>↑</button>
  <button aria-label="Move down" title="Move down" disabled={!tools.down} on:click={() => dispatch('action', { action: 'down' })}>↓</button>
  {#if tools.add.length}<button aria-expanded={adding} on:click={() => (adding = !adding)}>+ Add below</button>{/if}
  {#if tools.remove}<button class="remove" on:click={() => dispatch('action', { action: 'remove' })}>Remove</button>{/if}
  {#if adding}
    <div class="menu" class:up={menuUp} style="max-height:{menuRoom}px">{#each tools.add as t (t.type)}<button on:click={() => add(t.type)}>{t.label}</button>{/each}</div>
  {/if}
</div>

<style>
  .tools   { position: fixed; z-index: 2147483000; display: none; align-items: center; gap: 2px; padding: 4px; border-radius: 8px;
             background: #312e81; color: #fff; font: 600 13px/1 system-ui, sans-serif; box-shadow: 0 4px 14px rgb(0 0 0 / 0.25); }
  .shown   { display: flex; }
  .name    { padding: 0 8px; }
  button   { padding: 8px 9px; border: none; border-radius: 6px; background: none; color: inherit; font: inherit; cursor: pointer; }
  button:hover:not(:disabled), button:focus-visible { background: #4f46e5; }
  button:disabled { opacity: 0.4; cursor: default; }
  .remove  { color: #fecaca; }
  .menu    { position: absolute; top: calc(100% + 6px); right: 0; display: grid; grid-template-columns: 1fr 1fr; gap: 2px; min-width: 260px; overflow-y: auto;
             padding: 6px; border-radius: 8px; background: #312e81; box-shadow: 0 4px 14px rgb(0 0 0 / 0.25); }
  .menu.up { top: auto; bottom: calc(100% + 6px); }
  .menu button { text-align: left; }
</style>
