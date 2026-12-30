<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The ⚙ (settings) and ✕ (remove) buttons on a component in the builder
  preview. They show when the component is hovered or focused.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';

  /** What the buttons act on, for screen readers, e.g. "Add to cart". */
  export let name: string;
  /** Inside a table cell instead of over the component's corner. */
  export let inline = false;

  const dispatch = createEventDispatcher<{ settings: void; remove: void }>();
</script>

<span class="pdp-tools" class:inline>
  <button type="button" class="pdp-gear" aria-label="Settings for {name}" title="Settings" on:click|stopPropagation={() => dispatch('settings')}>⚙</button>
  <button type="button" class="pdp-x" aria-label="Remove {name}" title="Remove" on:click|stopPropagation={() => dispatch('remove')}>✕</button>
</span>

<style>
  .pdp-tools { position: absolute; top: 4px; right: 4px; display: flex; gap: 4px; z-index: 3; opacity: 0; transition: opacity .12s; }
  .pdp-tools.inline { top: 50%; right: 0; transform: translateY(-50%); }
  .pdp-tools:focus-within { opacity: 1; }
  :global(.pdp-item:hover) > .pdp-tools, :global(.pdp-specs tr:hover) .pdp-tools { opacity: 1; }
  button { width: 22px; height: 22px; padding: 0; border: 1px solid #d1d5db; border-radius: 50%; background: #fff;
           color: #6b7280; font: 11px/1 system-ui, sans-serif; cursor: pointer; }
  .pdp-x:hover { color: #b91c1c; border-color: #fca5a5; }
  .pdp-gear:hover { color: #4338ca; border-color: #a5b4fc; }
</style>
