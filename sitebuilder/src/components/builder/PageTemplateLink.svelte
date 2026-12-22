<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  The template this page was started from, with a way to edit it (new tab).
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { config } from '../../lib/stores/builderStore.js';
  import { loadTemplates, savedTemplates, templateOf } from '../../lib/controller/templateLibrary.js';

  onMount(loadTemplates);
  $: info = templateOf($config, $savedTemplates);
</script>

{#if info}
  <div class="tpl">
    <span>Template: <strong>{info.name}</strong>{info.builtin ? ' (built in)' : ''}</span>
    {#if !info.missing}
      <a href={info.editUrl} target="_blank" rel="noopener">{info.builtin ? 'Copy it to make your own ↗' : 'Edit the template ↗'}</a>
    {/if}
    <span class="hint">This page has its own copy: editing the template doesn't change it.</span>
  </div>
{/if}

<style>
  .tpl  { display: flex; flex-direction: column; gap: 4px; padding: 8px 10px; border-radius: 6px; background: #f3f4f6; color: #374151; font-size: 12px; }
  a     { color: #4f46e5; }
  .hint { color: #6b7280; font-size: 11px; }
</style>
