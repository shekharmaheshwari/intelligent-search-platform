<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->

<script lang="ts">
  /** The fields the product API can return: a toggle and a display label each. */
  import type { PdpFieldRow } from '../types';
  import { enabledCount, filterRows, relabel, setAll, toggleField } from '../pdp.helpers';

  export let rows: PdpFieldRow[];
  export let disabled = false;

  let filter = '';

  $: shown = filterRows(rows, filter);
  $: onCount = enabledCount(rows);
</script>

<div class="card">
  <div class="bar">
    <div class="count">Fields · {onCount} of {rows.length} returned</div>
    <div class="actions">
      <input class="filter" type="search" placeholder="Find a field" aria-label="Find a field" bind:value={filter} />
      <button type="button" class="ghost" {disabled} on:click={() => (rows = setAll(rows, true))}>Turn all on</button>
      <button type="button" class="ghost" {disabled} on:click={() => (rows = setAll(rows, false))}>Turn all off</button>
    </div>
  </div>

  {#if rows.length === 0}
    <p class="empty">No fields yet. Add documents to this index, then come back to choose fields.</p>
  {:else}
    <div class="scroll">
      <table>
        <thead>
          <tr><th class="on">Return</th><th>Field</th><th>Type</th><th class="lbl">Display label</th><th>Sample value</th></tr>
        </thead>
        <tbody>
          {#each shown as row (row.name)}
            <tr class:off={!row.enabled}>
              <td class="on">
                <input
                  type="checkbox"
                  checked={row.enabled}
                  {disabled}
                  aria-label={`Return ${row.name}`}
                  on:change={e => (rows = toggleField(rows, row.name, e.currentTarget.checked))}
                />
              </td>
              <td>
                <code>{row.name}</code>
                {#if row.missing}<span class="missing" title="Saved earlier, but no recent document has this field">not in documents</span>{/if}
              </td>
              <td class="type">{row.type || '—'}</td>
              <td class="lbl">
                <input
                  class="label-input"
                  type="text"
                  value={row.label}
                  maxlength="60"
                  {disabled}
                  aria-label={`Label for ${row.name}`}
                  on:input={e => (rows = relabel(rows, row.name, e.currentTarget.value))}
                />
              </td>
              <td class="sample" title={row.sample}>{row.sample}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
    {#if shown.length === 0}<p class="empty">No field matches “{filter}”.</p>{/if}
  {/if}
</div>

<style>
  .card { border: 1px solid var(--border); border-radius: 8px; background: var(--bg-2); overflow: hidden; }
  .bar {
    display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap;
    padding: 12px 14px; border-bottom: 1px solid var(--border);
  }
  .count { font-size: 13px; font-weight: 600; color: var(--text); }
  .actions { display: flex; gap: 8px; flex-wrap: wrap; }
  .filter, .label-input {
    background: var(--bg-3); border: 1px solid var(--border); border-radius: 6px;
    padding: 6px 9px; font-size: 13px; color: var(--text); font-family: inherit;
  }
  .filter:focus, .label-input:focus { outline: none; border-color: var(--accent); }
  .label-input { width: 100%; box-sizing: border-box; }
  .ghost {
    background: none; border: 1px solid var(--border-2); border-radius: 6px; color: var(--text-3);
    padding: 6px 10px; font-size: 12px; cursor: pointer;
  }
  .ghost:disabled { opacity: 0.5; cursor: default; }
  .scroll { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; min-width: 640px; }
  th, td { text-align: left; padding: 8px 12px; border-bottom: 1px solid var(--border); font-size: 13px; vertical-align: middle; }
  th { font-size: 11px; text-transform: uppercase; letter-spacing: .04em; color: var(--text-5); font-weight: 600; }
  th.on, td.on { width: 64px; }
  td.on input { width: 16px; height: 16px; accent-color: var(--accent); }
  th.lbl, td.lbl { width: 200px; }
  tr.off td:not(.on):not(.lbl) { color: var(--text-5); }
  code { font-size: 12px; color: var(--text-2, var(--text)); }
  .type { color: var(--text-5); }
  .sample { max-width: 260px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--text-4); }
  .missing {
    margin-left: 6px; font-size: 11px; color: #d97706; border: 1px solid rgba(217,119,6,.4);
    border-radius: 999px; padding: 1px 6px;
  }
  .empty { font-size: 13px; color: var(--text-5); padding: 14px; margin: 0; }
</style>
