<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /** A row of mutually exclusive option buttons (segmented control). */
  import { createEventDispatcher } from 'svelte';

  type V = $$Generic;
  export let options: { value: V; label: string; title?: string }[];
  export let value: V;
  export let label = '';

  const dispatch = createEventDispatcher<{ change: V }>();
</script>

<div class="opts" role="radiogroup" aria-label={label || undefined}>
  {#each options as o}
    <button type="button" role="radio" aria-checked={value === o.value} class:on={value === o.value}
            title={o.title} on:click={() => dispatch('change', o.value)}>{o.label}</button>
  {/each}
</div>

<style>
  .opts   { display: flex; gap: 4px; }
  button  { flex: 1; min-width: 0; height: 26px; padding: 0 6px; border: 1px solid #d1d5db; border-radius: 5px;
            background: #fff; font-size: 12px; color: #111; cursor: pointer; white-space: nowrap;
            overflow: hidden; text-overflow: ellipsis; }
  button:hover { border-color: #a5b4fc; }
  .on, .on:hover { background: #6366f1; border-color: #6366f1; color: #fff; }
</style>
