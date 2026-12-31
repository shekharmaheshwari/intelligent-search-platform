<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The cart page's components: drag one onto a cell in the preview (or press +),
  drag it back here (or press ✕) to take it off the page.
-->
<script lang="ts">
  import { dragItem, dropTarget } from '../../../lib/pdp/pdpDnd.js';
  import { setCartRows } from '../../../lib/cartpage/cartController.js';
  import { showComponent } from '../../../lib/cartpage/cartDesign.js';
  import { placed, removeItem } from '../../../lib/layout/layoutGrid.js';
  import { CART_COMPONENTS, type CartPageDesign } from '../../../lib/cartpage/cartTypes.js';

  export let design: CartPageDesign;

  $: onPage = new Set(placed(design.rows));
  $: free = CART_COMPONENTS.filter(c => !onPage.has(c.id)).length;
  const takeOff = (id: string) => setCartRows(removeItem(design.rows, id));
</script>

<section class="group" aria-label="Components" use:dropTarget={{ kind: 'field', on: true, onDrop: takeOff }}>
  <span class="group-label">Components <span class="count">{free} to place</span></span>
  <span class="hint">Drag onto any cell in the preview. Drag one back here to take it off the page.</span>
  <ul>
    {#each CART_COMPONENTS as c (c.id)}
      {@const isOn = onPage.has(c.id)}
      <li class:placed={isOn}>
        <div class="chip" data-placed={isOn} title={isOn ? 'On the page' : c.hint} use:dragItem={{ kind: 'field', id: c.id, on: !isOn }}>
          <span class="name">{c.label}</span>
          {#if isOn}
            <span class="tick" aria-label="Placed">✓</span>
            <button type="button" aria-label={`Remove ${c.label}`} on:click={() => takeOff(c.id)}>✕</button>
          {:else}
            <button type="button" aria-label={`Add ${c.label}`} on:click={() => setCartRows(showComponent(design.rows, c.id))}>+</button>
          {/if}
        </div>
      </li>
    {/each}
  </ul>
</section>

<style>
  .group { display: flex; flex-direction: column; gap: 6px; border-radius: 8px; }
  :global(.group.pdp-drop) { outline: 2px dashed #6366f1; outline-offset: 4px; background: rgba(99, 102, 241, .05); }
  .group-label { font-size: 12px; font-weight: 600; color: #374151; display: flex; justify-content: space-between; }
  .count { font-weight: 400; color: #6b7280; }
  .hint { font-size: 11px; color: #6b7280; line-height: 1.4; }
  ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 4px; }
  li { border: 1px solid #c7d2fe; border-radius: 6px; background: #fff; }
  li.placed { background: #f3f4f6; border-color: #e5e7eb; }
  .chip { display: flex; align-items: center; gap: 6px; padding: 6px 8px 6px 10px; font-size: 12px; color: #1f2937; cursor: grab; }
  .chip:hover { color: #4338ca; }
  .placed .chip { cursor: default; color: #9ca3af; }
  .name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .tick { color: #10b981; font-weight: 700; }
  button { min-width: 22px; height: 22px; border: 1px solid #d1d5db; border-radius: 4px; background: #fff; cursor: pointer;
           font-size: 11px; line-height: 1; padding: 0 4px; color: #4338ca; }
  :global(.chip.pdp-dragging) { opacity: .4; }
</style>
