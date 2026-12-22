<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  Switch the builder between the live preview and the layout of sections (reorder, hide).
-->
<script lang="ts">
  import { builderView } from '../../lib/stores/previewStore.js';
  export let canPreview = false;
</script>

<div class="view" role="group" aria-label="Builder view">
  <button class:on={$builderView === 'preview'} aria-pressed={$builderView === 'preview'} disabled={!canPreview}
          title={canPreview ? 'The page as shoppers see it, with your changes' : 'Choose an index or pipeline first'}
          on:click={() => builderView.set('preview')}>Preview</button>
  <button class:on={$builderView === 'layout'} aria-pressed={$builderView === 'layout'}
          title="Reorder and hide sections" on:click={() => builderView.set('layout')}>Layout</button>
</div>

<style>
  .view   { display: flex; border: 1px solid #d1d5db; border-radius: 6px; overflow: hidden; }
  button  { padding: 7px 12px; border: none; background: #fff; font-size: 12px; cursor: pointer; color: #374151; }
  button + button { border-left: 1px solid #e5e7eb; }
  .on     { background: #eef2ff; color: #4338ca; font-weight: 600; }
  button:disabled { opacity: .45; cursor: not-allowed; }
</style>
