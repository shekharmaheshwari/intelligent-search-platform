<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  One grid cell in the panel: its width, how many boxes it stacks, and for
  each box whether it is a card and how its items line up.
-->
<script lang="ts">
  import { setRows } from '../../../lib/pdp/pdpController.js';
  import { setAlign, setBoxed, setBoxes, setWidth } from '../../../lib/pdp/pdpGrid.js';
  import { GRID, type PdpAlign, type PdpRow } from '../../../lib/pdp/pdpTypes.js';

  export let rows: PdpRow[];
  export let row: number;
  export let index: number;
  /** Saves the changed rows (the cart page passes its own). */
  export let apply: (rows: PdpRow[]) => void = setRows;

  $: c = rows[row].cells[index];
  $: name = `Row ${row + 1}, cell ${index + 1}`;
  $: counts = Array.from({ length: GRID.maxBoxes }, (_, i) => i + 1);
  const ALIGNS: { key: PdpAlign; label: string; icon: string }[] = [
    { key: 'start', label: 'left', icon: '⇤' }, { key: 'center', label: 'centre', icon: '↔' }, { key: 'end', label: 'right', icon: '⇥' },
  ];
  const num = (e: Event) => Number((e.currentTarget as HTMLInputElement).value);
</script>

<div class="cell" style="flex:{c.width}">
  <label class="w">
    <input type="number" min={GRID.minWidth} max={100 - GRID.minWidth} value={c.width} disabled={rows[row].cells.length < 2}
           aria-label="{name} width (%)" on:change={e => apply(setWidth(rows, row, index, num(e)))} />%
  </label>
  <span class="boxes" role="group" aria-label="Boxes in {name}">
    {#each counts as n}
      <button type="button" class:on={c.boxes.length === n} aria-pressed={c.boxes.length === n}
              title="{n} box{n > 1 ? 'es' : ''} stacked" on:click={() => apply(setBoxes(rows, row, index, n))}>{n}</button>
    {/each}
  </span>
  {#each c.boxes as b, bi}
    <div class="box-row">
      <label class="card"><input type="checkbox" checked={b.boxed} aria-label="{name}, box {bi + 1} as a card"
             on:change={e => apply(setBoxed(rows, row, index, bi, e.currentTarget.checked))} />
        {c.boxes.length > 1 ? `Box ${bi + 1} card` : 'Card'}</label>
      <span class="aligns" role="group" aria-label="{name}, box {bi + 1} alignment">
        {#each ALIGNS as a}
          <button type="button" class:on={(b.align ?? 'start') === a.key} aria-pressed={(b.align ?? 'start') === a.key}
                  aria-label="Align {a.label}" title="Align {a.label}" on:click={() => apply(setAlign(rows, row, index, bi, a.key))}>{a.icon}</button>
        {/each}
      </span>
    </div>
  {/each}
</div>

<style>
  .cell { min-width: 0; display: flex; flex-direction: column; gap: 4px; padding: 6px; border: 1px dashed #c7d2fe; border-radius: 6px; background: #f5f7ff; }
  .w { display: flex; align-items: center; gap: 2px; font-size: 11px; color: #4b5563; }
  .w input { width: 100%; min-width: 0; padding: 3px 4px; border: 1px solid #d1d5db; border-radius: 4px; font-size: 11px; }
  .boxes { display: inline-flex; border: 1px solid #d1d5db; border-radius: 5px; overflow: hidden; align-self: flex-start; }
  .boxes button { width: 18px; height: 18px; border: 0; background: #fff; font-size: 10px; cursor: pointer; color: #374151; padding: 0; }
  .boxes button + button { border-left: 1px solid #e5e7eb; }
  .boxes button.on { background: #818cf8; color: #fff; font-weight: 600; }
  .box-row { display: flex; align-items: center; justify-content: space-between; gap: 4px; flex-wrap: wrap; }
  .aligns { display: inline-flex; border: 1px solid #d1d5db; border-radius: 5px; overflow: hidden; }
  .aligns button { width: 18px; height: 18px; border: 0; background: #fff; font-size: 10px; cursor: pointer; color: #374151; padding: 0; }
  .aligns button + button { border-left: 1px solid #e5e7eb; }
  .aligns button.on { background: #818cf8; color: #fff; }
  .card { display: flex; align-items: center; gap: 4px; font-size: 11px; color: #4b5563; cursor: pointer; white-space: nowrap; }
  .card input { width: 13px; height: 13px; accent-color: #6366f1; margin: 0; }
</style>
