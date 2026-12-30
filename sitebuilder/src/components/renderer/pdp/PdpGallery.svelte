<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Product images: a large image with thumbnails to switch between them.
-->
<script lang="ts">
  export let urls: string[];
  export let title: string;

  let current = 0;
  $: if (current >= urls.length) current = 0;
</script>

<div class="pdp-gallery-view">
  <div class="main">
    {#if urls.length}
      <img src={urls[current]} alt={title} />
    {:else}
      <div class="empty" aria-hidden="true">📦</div>
    {/if}
  </div>
  {#if urls.length > 1}
    <div class="thumbs" role="group" aria-label="Product images">
      {#each urls as url, i}
        <button type="button" class:on={i === current} aria-pressed={i === current}
                aria-label={`Image ${i + 1} of ${urls.length}`} on:click={() => (current = i)}>
          <img src={url} alt="" loading="lazy" />
        </button>
      {/each}
    </div>
  {/if}
</div>

<style>
  .pdp-gallery-view { display: flex; flex-direction: column; gap: 10px; }
  .main  { aspect-ratio: 1 / 1; border-radius: var(--radius-card, 12px); overflow: hidden;
           background: var(--surface-sunken, #f3f4f6); display: flex; align-items: center; justify-content: center; }
  .main img { width: 100%; height: 100%; object-fit: var(--img-fit, contain); }
  .empty { font-size: 48px; opacity: .5; }
  .thumbs { display: grid; grid-template-columns: repeat(auto-fill, minmax(64px, 1fr)); gap: 8px; }
  .thumbs button { padding: 0; aspect-ratio: 1 / 1; border: 2px solid transparent; border-radius: 8px; overflow: hidden;
                   background: var(--surface-sunken, #f3f4f6); cursor: pointer; }
  .thumbs button.on { border-color: var(--accent, #6366f1); }
  .thumbs img { width: 100%; height: 100%; object-fit: cover; }
</style>
