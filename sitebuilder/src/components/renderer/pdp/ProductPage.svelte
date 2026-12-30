<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  A product details page: the design's grid of rows and cells, each cell a
  stack of boxes showing their fields in their styles. Stable classes (.pdp-row, .pdp-cell, .pdp-box,
  .pdp-specs) are there for the page's custom CSS. In the builder preview
  (editable) anything can be dragged to any cell, and cells resized.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import PdpCell from './PdpCell.svelte';
  import PdpResizeHandle from './PdpResizeHandle.svelte';
  import { cleanRows, placed, setWidth } from '../../../lib/pdp/pdpGrid.js';
  import { lookCss } from '../../../lib/pdp/pdpLook.js';
  import { cellLookId, responsiveCss, rowLookId } from '../../../lib/pdp/pdpResponsive.js';
  import { asText, isTrue } from '../../../lib/pdp/pdpValues.js';
  import type { LookRef, PdpDesign, PdpEdit, PdpRow } from '../../../lib/pdp/pdpTypes.js';
  import type { Crumb } from '../../../lib/pdp/pdpLinks.js';

  export let product: Record<string, unknown>;
  export let labels: Record<string, string> = {};
  export let design: PdpDesign;
  export let indexId: string;
  export let pageId = '';
  /** Where "Back" goes; '' hides it. */
  export let backHref = '';
  /** The trail before the product, e.g. the store, then the tab the shopper came from. */
  export let crumbs: Crumb[] = [];
  /** Draw the Add to cart button where the design places it (off when the page has no cart). */
  export let cart = true;
  /** Builder preview: drag anything to any cell, resize cells. Never on the live store. */
  export let editable = false;

  const dispatch = createEventDispatcher<{ edit: PdpEdit }>();
  const rowEls: (HTMLElement | null)[] = [];
  let live: { row: number; cell: number; width: number } | null = null;

  $: fields = new Map(design.fields.map(f => [f.name, f]));
  $: saved = cleanRows(design.rows, new Set(fields.keys()));
  $: clearLive(design.rows);
  $: rows = live ? setWidth(saved, live.row, live.cell, live.width) : saved;
  // Tablet and mobile looks, as media queries (desktop looks are the inline styles).
  $: responsive = responsiveCss({ rows, looks: design.looks });
  $: heading = design.fields.find(f => f.style === 'heading' && placed(rows).includes(f.name));
  $: title = asText(heading ? product[heading.name] : product.title ?? product.name ?? '');
  $: stock = design.fields.find(f => f.style === 'stock' && f.name in product);
  $: soldOut = stock ? !isTrue(product[stock.name]) : false;

  function clearLive(_: PdpRow[]) { live = null; }
  const offsetOf = (r: PdpRow, c: number) => r.cells.slice(0, c).reduce((s, x) => s + x.width, 0);
  const settings = (target: LookRef) => dispatch('edit', { kind: 'settings', target });
  const cols = (r: PdpRow) => r.cells.map(c => `${c.width}fr`).join(' ');

  function dropped(row: number, cell: number, e: CustomEvent<{ box: number; ids: string[]; before: string | null }>) {
    const to = { row, cell, box: e.detail.box };
    for (const id of e.detail.ids) dispatch('edit', { kind: 'place', id, to, before: e.detail.before });
  }
  function removed(e: CustomEvent<string[]>) {
    for (const id of e.detail) dispatch('edit', { kind: 'remove', id });
  }
  function resized(row: number, cell: number, width: number) {
    live = { row, cell, width };
    dispatch('edit', { kind: 'width', row, cell, width });
  }
</script>

{#if responsive}{@html `<style data-pdp-responsive>${responsive}</style>`}{/if}
<article class="pdp" class:editing={editable}>
  {#each rows as r, ri}
    <div class="pdp-row" style="grid-template-columns:{cols(r)};{lookCss(r, 'row')}" data-pdp-look={rowLookId(ri)} bind:this={rowEls[ri]}>
      {#if editable}<button type="button" class="pdp-gear row-gear" aria-label="Settings for row {ri + 1}" title="Row {ri + 1} settings"
                            on:click={() => settings({ kind: 'row', row: ri })}>⚙</button>{/if}
      {#each r.cells as c, ci}
        <div class="pdp-slot" style={lookCss(c, 'cell') || undefined} data-pdp-look={cellLookId(ri, ci)}>
          {#if editable}<button type="button" class="pdp-gear cell-gear" aria-label="Settings for row {ri + 1}, cell {ci + 1}" title="Cell settings"
                                on:click={() => settings({ kind: 'cell', row: ri, cell: ci })}>⚙</button>{/if}
          <PdpCell cell={c} {fields} {product} {labels} {title} {editable} {cart} stickyCart={design.sticky_cart}
                   {pageId} {indexId} {soldOut} {backHref} {crumbs} looks={design.looks ?? {}}
                   on:drop={e => dropped(ri, ci, e)} on:remove={removed} on:settings={e => settings({ kind: 'item', id: e.detail })} />
          {#if editable && ci < r.cells.length - 1}
            <PdpResizeHandle width={c.width} offset={offsetOf(r, ci)} row={() => rowEls[ri]}
                             on:live={e => (live = { row: ri, cell: ci, width: e.detail })}
                             on:done={e => resized(ri, ci, e.detail)} />
          {/if}
        </div>
      {/each}
    </div>
  {/each}
  {#if editable && !rows.length}<p class="pdp-empty">Add a row in the panel to start laying out the page.</p>{/if}
</article>

<style>
  .pdp { max-width: var(--content-max, 1160px); margin: 0 auto; padding: 20px var(--side-pad, 24px) 56px;
         display: flex; flex-direction: column; gap: 32px; color: var(--text, #111827); font-family: var(--font, inherit); }
  .pdp-row { position: relative; display: grid; gap: 32px; align-items: start; }
  .pdp-slot { position: relative; min-width: 0; }
  .pdp-gear { position: absolute; z-index: 4; width: 22px; height: 22px; padding: 0; border: 1px solid #c7d2fe; border-radius: 6px;
              background: #eef2ff; color: #4338ca; font: 12px/1 system-ui, sans-serif; cursor: pointer; opacity: 0; transition: opacity .12s; }
  .row-gear { top: -11px; left: -11px; }
  .cell-gear { top: -11px; left: 14px; background: #fff; }
  .pdp-row:hover > .row-gear, .pdp-slot:hover > .cell-gear, .pdp-gear:focus-visible { opacity: 1; }
  .pdp-empty { font: 13px system-ui, sans-serif; color: #6b7280; padding: 40px; text-align: center; border: 1px dashed #c7d2fe; border-radius: 8px; }
  @media (max-width: 720px) {
    .pdp-row { grid-template-columns: 1fr !important; gap: 20px; }
  }
</style>
