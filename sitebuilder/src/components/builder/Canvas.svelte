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
  import { isImageSearchAvailable } from '../../lib/repository/ispRepository.js';

  // Whether the chosen index has image search turned on in ISP (re-checked when the index changes).
  let imageReadyFor = '';
  let imageReady = false;
  $: if ($config.index_id !== imageReadyFor) checkImageSearch($config.index_id);
  async function checkImageSearch(id: string) {
    imageReadyFor = id;
    imageReady = false;
    const ok = id ? await isImageSearchAvailable(id) : false;
    if (imageReadyFor === id) imageReady = ok;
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
</style>
