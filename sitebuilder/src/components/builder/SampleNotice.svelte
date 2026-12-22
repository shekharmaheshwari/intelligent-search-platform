<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Says which sections won't be on the live page because they still hold sample
  text, before and after publishing.
-->
<script lang="ts">
  import { editingTemplate } from '../../lib/controller/templateEditController.js';
  import { sampleSections, useAllSamples } from '../../lib/controller/sampleController.js';

  $: n = $sampleSections.length;
</script>

{#if n && !$editingTemplate}
  <div class="notice" role="status">
    <span>{n === 1 ? '1 section still has sample text and won’t show on the live page.'
                   : `${n} sections still have sample text and won’t show on the live page.`} Edit the text, or keep it as it is.</span>
    <button on:click={useAllSamples}>Use all sample text</button>
  </div>
{/if}

<style>
  .notice { display: flex; align-items: center; gap: 12px; padding: 8px 20px; background: #fffbeb; border-bottom: 1px solid #fcd34d; color: #92400e; font-size: 13px; }
  .notice span { flex: 1; }
  button  { padding: 4px 10px; border: 1px solid #d97706; border-radius: 6px; background: #fff; color: #92400e; font: inherit; font-weight: 600; cursor: pointer; }
</style>
