<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  A designed page's grid: rows split into cells, each cell a stack of boxes,
  each box its components top to bottom. What a component looks like comes
  from the "item" slot. In the builder preview (editable) components can be
  dragged to any box, cells resized, and every row, cell and component has ⚙
  and ✕. Stable classes (.layout-row, .layout-cell, .layout-box) are there
  for the page's custom CSS.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import PdpResizeHandle from '../pdp/PdpResizeHandle.svelte';
  import PdpItemTools from '../pdp/PdpItemTools.svelte';
  import { setWidth } from '../../../lib/layout/layoutGrid.js';
  import { lookCss } from '../../../lib/layout/layoutLook.js';
  import { cellLookId, itemLookId, responsiveCss, rowLookId } from '../../../lib/layout/layoutResponsive.js';
  import { dragItem, dropTarget } from '../../../lib/pdp/pdpDnd.js';
  import type { LayoutEdit, LayoutLook, LayoutRow, LookRef } from '../../../lib/layout/layoutTypes.js';

  export let rows: LayoutRow[];
  export let looks: Record<string, LayoutLook> = {};
  /** A component's name for screen readers. */
  export let nameOf: (id: string) => string = id => id;
  /** Which component ids to draw (others are skipped, e.g. a hidden one). */
  export let shows: (id: string) => boolean = () => true;
  export let editable = false;
  /** Class on the outer element, e.g. "cart-page". */
  export let kind = '';

  const dispatch = createEventDispatcher<{ edit: LayoutEdit }>();
  const rowEls: (HTMLElement | null)[] = [];
  let live: { row: number; cell: number; width: number } | null = null;

  $: clearLive(rows);
  $: shown = live ? setWidth(rows, live.row, live.cell, live.width) : rows;
  $: responsive = responsiveCss({ rows: shown, looks });
  $: look = (id: string) => lookCss(looks[id], 'item') || undefined;

  function clearLive(_: LayoutRow[]) { live = null; }
  const cols = (r: LayoutRow) => r.cells.map(c => `${c.width}fr`).join(' ');
  const offsetOf = (r: LayoutRow, c: number) => r.cells.slice(0, c).reduce((s, x) => s + x.width, 0);
  const settings = (target: LookRef) => dispatch('edit', { kind: 'settings', target });
  const drop = (row: number, cell: number, box: number) => (id: string, before: string | null) =>
    dispatch('edit', { kind: 'place', id, to: { row, cell, box }, before });
  function resized(row: number, cell: number, width: number) {
    live = { row, cell, width };
    dispatch('edit', { kind: 'width', row, cell, width });
  }
</script>

{#if responsive}{@html `<style data-layout-responsive>${responsive}</style>`}{/if}
<article class="layout {kind}" class:editing={editable}>
  {#each shown as r, ri}
    <div class="layout-row" style="grid-template-columns:{cols(r)};{lookCss(r, 'row')}" data-pdp-look={rowLookId(ri)} bind:this={rowEls[ri]}>
      {#if editable}<button type="button" class="layout-gear row-gear" aria-label="Settings for row {ri + 1}" title="Row {ri + 1} settings"
                            on:click={() => settings({ kind: 'row', row: ri })}>⚙</button>{/if}
      {#each r.cells as c, ci}
        <div class="layout-slot" style={lookCss(c, 'cell') || undefined} data-pdp-look={cellLookId(ri, ci)}>
          {#if editable}<button type="button" class="layout-gear cell-gear" aria-label="Settings for row {ri + 1}, cell {ci + 1}" title="Cell settings"
                                on:click={() => settings({ kind: 'cell', row: ri, cell: ci })}>⚙</button>{/if}
          <div class="layout-cell" data-cell="{ri}-{ci}">
            {#each c.boxes as b, bi (bi)}
              <div class="layout-box align-{b.align ?? 'start'}" class:boxed={b.boxed} class:editing={editable}
                   use:dropTarget={{ kind: 'field', on: editable, onDrop: drop(ri, ci, bi) }}>
                {#each b.items.filter(shows) as id (id)}
                  <div class="layout-item" style={look(id)} data-pdp-look={itemLookId(id)} data-item={id}
                       use:dragItem={{ kind: 'field', id, on: editable }}>
                    <slot name="item" {id} />
                    {#if editable}<PdpItemTools name={nameOf(id)} on:remove={() => dispatch('edit', { kind: 'remove', id })}
                                                on:settings={() => settings({ kind: 'item', id })} />{/if}
                  </div>
                {/each}
                {#if editable && !b.items.some(shows)}<p class="empty">Drop a component here</p>{/if}
              </div>
            {/each}
          </div>
          {#if editable && ci < r.cells.length - 1}
            <PdpResizeHandle width={c.width} offset={offsetOf(r, ci)} row={() => rowEls[ri]}
                             on:live={e => (live = { row: ri, cell: ci, width: e.detail })}
                             on:done={e => resized(ri, ci, e.detail)} />
          {/if}
        </div>
      {/each}
    </div>
  {/each}
  {#if editable && !shown.length}<p class="layout-none">Add a row in the panel to start laying out the page.</p>{/if}
</article>

<style>
  .layout { max-width: var(--content-max, 1160px); margin: 0 auto; padding: 20px var(--side-pad, 24px) 56px; width: 100%; box-sizing: border-box;
            display: flex; flex-direction: column; gap: 28px; color: var(--text, #111827); font-family: var(--font, inherit); }
  .layout-row { position: relative; display: grid; gap: 32px; align-items: start; }
  .layout-slot { position: relative; min-width: 0; }
  .layout-cell { display: flex; flex-direction: column; gap: 20px; min-width: 0; }
  .layout-box { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
  .align-center { text-align: center; align-items: center; }
  .align-end { text-align: right; align-items: flex-end; }
  .boxed { padding: 18px; border: 1px solid var(--border, #e5e7eb); border-radius: var(--radius-card, 12px); background: var(--surface, #fff); }
  .layout-item { min-width: 0; }
  .layout-box.editing { outline: 1px dashed #d5d9f5; outline-offset: 6px; border-radius: 6px; min-height: 60px; }
  :global(.pdp-drop).editing { outline: 2px dashed #6366f1; background: rgba(99, 102, 241, 0.05); }
  .editing .layout-item { position: relative; cursor: grab; border-radius: 4px; }
  .editing .layout-item:hover { box-shadow: 0 0 0 1px #c7d2fe; }
  .layout-gear { position: absolute; z-index: 4; width: 22px; height: 22px; padding: 0; border: 1px solid #c7d2fe; border-radius: 6px;
                 background: #eef2ff; color: #4338ca; font: 12px/1 system-ui, sans-serif; cursor: pointer; opacity: 0; transition: opacity .12s; }
  .row-gear { top: -11px; left: -11px; }
  .cell-gear { top: -11px; left: 14px; background: #fff; }
  .layout-row:hover > .row-gear, .layout-slot:hover > .cell-gear, .layout-gear:focus-visible { opacity: 1; }
  .empty { margin: 0; font: 12px system-ui, sans-serif; color: #6b7280; padding: 18px; text-align: center; }
  .layout-none { font: 13px system-ui, sans-serif; color: #6b7280; padding: 40px; text-align: center; border: 1px dashed #c7d2fe; border-radius: 8px; }
  @media (max-width: 720px) {
    .layout-row { grid-template-columns: 1fr !important; gap: 20px; }
  }
</style>
