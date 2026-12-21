<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  A list of objects (cards, events, footer columns…): each item is a group of
  sub-fields drawn by SectionField. Emits `change` with the whole list.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import type { FieldSpec } from '../../../lib/layout/fields.js';
  import SectionField from './SectionField.svelte';

  export let label: string;
  export let item: string;
  export let max: number;
  export let fields: FieldSpec[];
  export let value: unknown;

  const dispatch = createEventDispatcher<{ change: unknown }>();
  let open = -1;

  $: list = (Array.isArray(value) ? value : []).filter(x => x && typeof x === 'object') as Record<string, unknown>[];

  function emit(next: Record<string, unknown>[]) { dispatch('change', next.length ? next : undefined); }
  function setKey(i: number, key: string, v: unknown) {
    emit(list.map((it, j) => {
      if (j !== i) return it;
      const copy = { ...it };
      if (v === undefined || v === '') delete copy[key]; else copy[key] = v;
      return copy;
    }));
  }
  function add() { emit([...list, {}]); open = list.length; }
  function remove(i: number) { emit(list.filter((_, j) => j !== i)); open = -1; }
  function move(i: number, by: number) {
    const j = i + by;
    if (j < 0 || j >= list.length) return;
    const next = [...list];
    [next[i], next[j]] = [next[j], next[i]];
    emit(next);
    open = j;
  }
  const title = (it: Record<string, unknown>, i: number) =>
    String(it.title || it.label || it.value || it.date || `${item} ${i + 1}`).slice(0, 40);
</script>

<div class="items" aria-label={label}>
  {#each list as it, i}
    <div class="item">
      <div class="head">
        <button type="button" class="name" aria-expanded={open === i} on:click={() => (open = open === i ? -1 : i)}>{title(it, i)}</button>
        <button type="button" class="icon" aria-label="Move {item} {i + 1} up" on:click={() => move(i, -1)}>↑</button>
        <button type="button" class="icon" aria-label="Move {item} {i + 1} down" on:click={() => move(i, 1)}>↓</button>
        <button type="button" class="icon" aria-label="Remove {item} {i + 1}" on:click={() => remove(i)}>✕</button>
      </div>
      {#if open === i}
        <div class="body">
          {#each fields as f (f.key)}
            <SectionField spec={f} value={it[f.key]} on:change={e => setKey(i, f.key, e.detail)} />
          {/each}
        </div>
      {/if}
    </div>
  {/each}
  {#if list.length < max}<button type="button" class="add" on:click={add}>+ Add {item.toLowerCase()}</button>{/if}
</div>

<style>
  .items { display: flex; flex-direction: column; gap: 4px; }
  .item  { border: 1px solid #e5e7eb; border-radius: 6px; }
  .head  { display: flex; align-items: center; gap: 2px; padding: 2px 4px; }
  .name  { flex: 1; text-align: left; border: none; background: none; font-size: 12px; cursor: pointer; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .icon  { border: none; background: none; font-size: 11px; color: #6b7280; cursor: pointer; padding: 2px 4px; }
  .body  { display: flex; flex-direction: column; gap: 6px; padding: 6px 8px; border-top: 1px solid #f3f4f6; }
  .add   { align-self: flex-start; border: none; background: none; font-size: 12px; color: #6366f1; cursor: pointer; padding: 2px 4px; }
</style>
