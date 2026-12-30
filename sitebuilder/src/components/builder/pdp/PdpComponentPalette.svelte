<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Components that can go on the product page. Drag one onto any cell in the
  preview (or press +). Once placed it is greyed out and can't be dropped again;
  drag it from the preview back onto this list (or press ✕) to take it off.
-->
<script lang="ts">
  import PdpComponentOptions from './PdpComponentOptions.svelte';
  import { dragItem, dropTarget } from '../../../lib/pdp/pdpDnd.js';
  import { paletteItems } from '../../../lib/pdp/pdpPalette.js';
  import { setFields, setRows } from '../../../lib/pdp/pdpController.js';
  import { setLabel, setStyle, showItem } from '../../../lib/pdp/pdpDesign.js';
  import { removeItem } from '../../../lib/pdp/pdpGrid.js';
  import type { PdpDesign } from '../../../lib/pdp/pdpTypes.js';

  export let design: PdpDesign;
  /** ISP's field labels. */
  export let labels: Record<string, string> = {};

  $: items = paletteItems(design, labels);
  $: free = items.filter(i => !i.placed).length;
  $: byName = new Map(design.fields.map(f => [f.name, f]));
  let open = '';

  const takeOff = (id: string) => { setRows(removeItem(design.rows, id)); if (open === id) open = ''; };
</script>

<section class="group" aria-label="Components" use:dropTarget={{ kind: 'field', on: true, onDrop: takeOff }}>
  <span class="group-label">Components <span class="count">{free} to place</span></span>
  <span class="hint">Drag onto any cell in the preview. Drag one back here to take it off the page.</span>
  <ul>
    {#each items as i (i.id)}
      {@const f = byName.get(i.id)}
      <li class:placed={i.placed}>
        <div class="chip" data-placed={i.placed} title={i.placed ? 'On the page' : 'Drag onto the preview'}
             use:dragItem={{ kind: 'field', id: i.id, on: !i.placed }}>
          <span class="name">{i.label}</span>
          {#if i.placed}
            <span class="tick" aria-label="Placed">✓</span>
            {#if f}
              <button type="button" aria-expanded={open === i.id} aria-label={`Style ${i.label}`}
                      on:click={() => (open = open === i.id ? '' : i.id)}>Aa</button>
            {/if}
            <button type="button" aria-label={`Remove ${i.label}`} on:click={() => takeOff(i.id)}>✕</button>
          {:else}
            <span class="style">{i.style}</span>
            <button type="button" aria-label={`Add ${i.label}`} on:click={() => setRows(showItem(design.rows, i.id))}>+</button>
          {/if}
        </div>
        {#if f && i.placed && open === i.id}
          <PdpComponentOptions field={f} ispLabel={labels[f.name] ?? f.name}
            on:style={e => setFields(setStyle(design.fields, f.name, e.detail))}
            on:label={e => setFields(setLabel(design.fields, f.name, e.detail))} />
        {/if}
      </li>
    {/each}
  </ul>
  <slot />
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
  .style { font-size: 10px; text-transform: uppercase; letter-spacing: .04em; color: #6b7280; }
  .tick { color: #10b981; font-weight: 700; }
  button { min-width: 22px; height: 22px; border: 1px solid #d1d5db; border-radius: 4px; background: #fff; cursor: pointer;
           font-size: 11px; line-height: 1; padding: 0 4px; color: #4338ca; }
  :global(.chip.pdp-dragging) { opacity: .4; }
</style>
