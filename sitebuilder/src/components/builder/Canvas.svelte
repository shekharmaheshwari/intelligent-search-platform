<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import { dndzone } from 'svelte-dnd-action';
  import { config, selectedId, reorderBlocks, pipelineTabs, editingTab } from '../../lib/stores/builderStore.js';
  import { editTab } from '../../lib/controller/pageController.js';
  import NavBlock    from './blocks/NavBlock.svelte';
  import SearchBlock from './blocks/SearchBlock.svelte';
  import GridBlock   from './blocks/GridBlock.svelte';
  import FooterBlock from './blocks/FooterBlock.svelte';
  import BannerBlock from './blocks/BannerBlock.svelte';
  import { addBanner, bannerCount } from '../../lib/controller/bannerController.js';
  import { MAX_BANNERS } from '../../lib/banner/banner.js';
  import { isImageSearchAvailable } from '../../lib/repository/ispRepository.js';
  import { isPipelineImageSearchAvailable } from '../../lib/repository/pipelineRepository.js';

  // Whether the chosen index (or any source of the chosen pipeline) has image
  // search turned on in ISP; re-checked when the choice changes.
  let imageReadyFor = '';
  let imageReady = false;
  $: imageSource = $config.pipeline_id ? `p:${$config.pipeline_id}` : $config.index_id ? `i:${$config.index_id}` : '';
  $: if (imageSource !== imageReadyFor) checkImageSearch(imageSource);
  async function checkImageSearch(key: string) {
    imageReadyFor = key;
    imageReady = false;
    const id = key.slice(2);
    const ok = !key ? false
      : key.startsWith('p:') ? await isPipelineImageSearchAvailable(id) : await isImageSearchAvailable(id);
    if (imageReadyFor === key) imageReady = ok;
  }
  /** Camera in the search-bar previews: hidden when Photo search is off, faded when the index lacks it. */
  let camera: 'none' | 'on' | 'unavailable';
  $: camera = !$config.features.image_search ? 'none' : imageReady ? 'on' : 'unavailable';

  function handleSort(e: CustomEvent) {
    reorderBlocks(e.detail.items);
  }
  function handleFinalize(e: CustomEvent) {
    reorderBlocks(e.detail.items);
  }
</script>

<div class="canvas">
  <div class="canvas-inner"
    use:dndzone={{ items: $config.blocks, flipDurationMs: 150 }}
    on:consider={handleSort}
    on:finalize={handleFinalize}
  >
    {#each $config.blocks as block (block.id)}
      <div
        class="block-wrap"
        class:block-hidden={!block.visible}
        class:block-selected={$selectedId === block.id}
        on:click={() => selectedId.set(block.id)}
        role="button"
        tabindex="0"
        on:keydown={e => e.key === 'Enter' && selectedId.set(block.id)}
      >
        <div class="block-handle" title="Drag to reorder">⠿</div>

        <div class="block-content">
          {#if block.type === 'nav'}
            <NavBlock accent_color={$config.accent_color} logo_text={$config.logo_text} theme={$config.theme} {camera} />
          {:else if block.type === 'search'}
            <SearchBlock accent_color={$config.accent_color} theme={$config.theme} {camera} />
          {:else if block.type === 'grid'}
            <GridBlock columns={$config.grid.desktop} accent_color={$config.accent_color} theme={$config.theme}
                       tabs={$config.pipeline_id ? $pipelineTabs : []} activeTab={$editingTab}
                       on:tab={e => editTab(e.detail)} />
          {:else if block.type === 'footer'}
            <FooterBlock footer_text={$config.footer_text} accent_color={$config.accent_color} theme={$config.theme} />
          {:else if block.type === 'banner'}
            <BannerBlock banner={block.banner} accent_color={$config.accent_color} theme={$config.theme} />
          {/if}
        </div>

        <button
          class="block-toggle"
          title={block.visible ? 'Hide section' : 'Show section'}
          on:click|stopPropagation={() => {
            config.update(c => ({
              ...c,
              blocks: c.blocks.map(b => b.id === block.id ? { ...b, visible: !b.visible } : b)
            }));
          }}
        >
          {block.visible ? '👁' : '🚫'}
        </button>
      </div>
    {/each}
  </div>
  <div class="add-row">
    <button class="add-banner" on:click={() => addBanner()} disabled={bannerCount($config.blocks) >= MAX_BANNERS}
            title="Adds it below the selected section; drag it to move it">+ Add banner</button>
    {#if bannerCount($config.blocks) >= MAX_BANNERS}<span>A page can have {MAX_BANNERS} banners.</span>{/if}
  </div>
</div>

<style>
  .canvas        { flex: 1; overflow-y: auto; background: #f3f4f6; padding: 24px; }
  .canvas-inner  { display: flex; flex-direction: column; gap: 8px; max-width: 860px; margin: 0 auto; }

  .block-wrap {
    position: relative; border-radius: 8px; border: 2px solid transparent;
    cursor: pointer; transition: border-color 0.15s;
    background: #fff; overflow: hidden;
  }
  .block-wrap:hover   { border-color: #c7d2fe; }
  .block-selected     { border-color: #6366f1 !important; }
  .block-hidden       { opacity: 0.35; }

  .block-handle {
    position: absolute; left: 6px; top: 50%; transform: translateY(-50%);
    font-size: 16px; color: #9ca3af; cursor: grab; z-index: 10; user-select: none;
    padding: 4px;
  }
  .block-content { padding-left: 28px; padding-right: 34px; }

  .block-toggle {
    position: absolute; right: 8px; top: 50%; transform: translateY(-50%);
    background: none; border: none; cursor: pointer; font-size: 14px;
    padding: 4px; border-radius: 4px; opacity: 0.6;
    z-index: 10;
  }
  .block-toggle:hover { opacity: 1; background: #f3f4f6; }
  .add-row    { max-width: 860px; margin: 12px auto 0; display: flex; align-items: center; gap: 10px; font-size: 12px; color: #6b7280; }
  .add-banner { padding: 8px 14px; border: 1px dashed #a5b4fc; border-radius: 8px; background: #eef2ff; color: #4338ca;
                font-weight: 600; cursor: pointer; }
  .add-banner:disabled { opacity: .5; cursor: default; }
</style>
