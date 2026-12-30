<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The bar on a cell's right edge in the builder preview: drag it, or use the
  arrow keys, to change how much of the row the cell takes.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import { resizer } from '../../../lib/pdp/pdpDnd.js';

  /** The cell's width and the widths of the cells before it, in % of the row. */
  export let width: number;
  export let offset = 0;
  export let row: () => HTMLElement | null;

  const dispatch = createEventDispatcher<{ live: number; done: number }>();
  const toWidth = (boundary: number) => Math.round(boundary - offset);

  function onKey(e: KeyboardEvent) {
    const step = e.key === 'ArrowRight' ? 5 : e.key === 'ArrowLeft' ? -5 : 0;
    if (!step) return;
    e.preventDefault();
    dispatch('done', width + step);
  }
</script>

<div class="pdp-resize" role="slider" tabindex="0" aria-label="Column width" aria-orientation="horizontal"
     aria-valuemin={10} aria-valuemax={90} aria-valuenow={width} aria-valuetext="{width}% of the row"
     title="Drag to resize" on:keydown={onKey}
     use:resizer={{ row, reversed: false, onLive: p => dispatch('live', toWidth(p)), onDone: p => dispatch('done', toWidth(p)) }}>
  <span class="bar"></span><span class="tip">{width}%</span>
</div>

<style>
  .pdp-resize { position: absolute; top: 0; bottom: 0; right: -22px; width: 12px; cursor: col-resize; touch-action: none;
                display: flex; justify-content: center; outline: none; z-index: 3; }
  .bar { width: 4px; border-radius: 2px; background: #e0e7ff; transition: background .15s; }
  .pdp-resize:hover .bar, .pdp-resize:focus-visible .bar, .pdp-resize:active .bar { background: #6366f1; }
  .tip { position: absolute; top: 6px; font: 600 10.5px/1 system-ui, sans-serif; color: #fff; background: #6366f1;
         padding: 3px 6px; border-radius: 4px; opacity: 0; pointer-events: none; white-space: nowrap; }
  .pdp-resize:hover .tip, .pdp-resize:focus-visible .tip, .pdp-resize:active .tip { opacity: 1; }
  @media (max-width: 720px) { .pdp-resize { display: none; } }
</style>
