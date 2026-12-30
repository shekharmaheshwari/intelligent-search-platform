<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The product page grid: start from a ready-made layout, then add, remove and
  reorder rows, split each into 1–4 cells, and stack up to 4 boxes in each cell.
  Spacing, size and colours are set from the ⚙ on each row, cell and component in the preview.
-->
<script lang="ts">
  import PdpCellSettings from './PdpCellSettings.svelte';
  import { setRows } from '../../../lib/pdp/pdpController.js';
  import { addRow, moveRow, placed, presetRows, removeRow, setCells } from '../../../lib/pdp/pdpGrid.js';
  import { GRID, PRESETS, type PdpDesign, type PdpPreset } from '../../../lib/pdp/pdpTypes.js';

  export let design: PdpDesign;

  $: rows = design.rows;
  const usePreset = (p: PdpPreset) => setRows(presetRows(p, placed(rows), design.fields));
</script>

<div class="group">
  <span class="group-label" id="pdp-preset-label">Start from</span>
  <div class="presets" role="group" aria-labelledby="pdp-preset-label">
    {#each PRESETS as p}<button type="button" on:click={() => usePreset(p.key)}>{p.label}</button>{/each}
  </div>
  <span class="hint">Keeps the fields you show and lays them out again. Phones always show cells one under another. A cell's boxes stack top to bottom.</span>
</div>

<div class="group">
  <span class="group-label">Grid</span>
  {#each rows as r, ri (ri)}
    <section class="row" aria-label="Row {ri + 1}">
      <div class="row-head">
        <b>Row {ri + 1}</b>
        <span class="cols" role="group" aria-label="Cells in row {ri + 1}">
          {#each [1, 2, 3, 4] as n}
            <button type="button" class:on={r.cells.length === n} aria-pressed={r.cells.length === n}
                    on:click={() => setRows(setCells(rows, ri, n))}>{n}</button>
          {/each}
        </span>
        <button type="button" class="icon" aria-label="Move row {ri + 1} up" disabled={ri === 0} on:click={() => setRows(moveRow(rows, ri, -1))}>↑</button>
        <button type="button" class="icon" aria-label="Move row {ri + 1} down" disabled={ri === rows.length - 1} on:click={() => setRows(moveRow(rows, ri, 1))}>↓</button>
        <button type="button" class="icon" aria-label="Delete row {ri + 1}" on:click={() => setRows(removeRow(rows, ri))}>✕</button>
      </div>
      <div class="cells">
        {#each r.cells as _, ci}<PdpCellSettings {rows} row={ri} index={ci} />{/each}
      </div>
    </section>
  {/each}
  <button type="button" class="add" disabled={rows.length >= GRID.maxRows} on:click={() => setRows(addRow(rows, 2))}>+ Add row</button>
</div>

<style>
  .group { display: flex; flex-direction: column; gap: 8px; }
  .group-label { font-size: 12px; font-weight: 600; color: #374151; }
  .hint { font-size: 11px; color: #6b7280; line-height: 1.4; }
  .presets { display: grid; grid-template-columns: 1fr 1fr; gap: 4px; }
  .presets button, .add { padding: 7px 4px; border: 1px solid #d1d5db; border-radius: 6px; background: #fff; font-size: 11.5px; cursor: pointer; color: #374151; }
  .presets button:hover, .add:hover:not(:disabled) { border-color: #6366f1; color: #4338ca; }
  .row { border: 1px solid #e5e7eb; border-radius: 8px; padding: 8px; background: #fff; display: flex; flex-direction: column; gap: 8px; }
  .row-head { display: flex; align-items: center; gap: 4px; font-size: 12px; color: #111827; }
  .row-head b { flex: 1; font-weight: 600; }
  .cols { display: inline-flex; border: 1px solid #d1d5db; border-radius: 5px; overflow: hidden; margin-right: 4px; }
  .cols button { width: 22px; height: 22px; border: 0; background: #fff; font-size: 11px; cursor: pointer; color: #374151; }
  .cols button + button { border-left: 1px solid #e5e7eb; }
  .cols button.on { background: #6366f1; color: #fff; font-weight: 600; }
  .icon { width: 22px; height: 22px; border: 1px solid #d1d5db; border-radius: 5px; background: #fff; cursor: pointer; font-size: 11px; padding: 0; color: #374151; }
  .icon:disabled, .add:disabled { opacity: .35; cursor: default; }
  .cells { display: flex; gap: 4px; }
</style>
