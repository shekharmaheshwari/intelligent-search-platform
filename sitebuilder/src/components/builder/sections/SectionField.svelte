<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  One content or style field of a section, drawn from its FieldSpec
  (lib/layout/fields.ts). Emits `change` with the new value (undefined = clear).
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import type { FieldSpec } from '../../../lib/layout/fields.js';
  import ItemsField from './ItemsField.svelte';
  import SourceField from './SourceField.svelte';
  import { filtersFromText, filtersToText } from '../../../lib/layout/filterText.js';

  export let spec: FieldSpec;
  export let value: unknown;

  const dispatch = createEventDispatcher<{ change: unknown }>();
  const set = (v: unknown) => dispatch('change', v);

  type Pair = { label: string; url?: string; query?: string };
  $: f = spec.field;
  $: pairs = (Array.isArray(value) ? value : []).map(v =>
    typeof v === 'string' ? { label: v, query: v } : (v as Pair));
  $: lines = Array.isArray(value) ? (value as string[]).join('\n') : '';
  $: second = f.kind === 'chips' ? 'query' : 'url';

  function setPair(i: number, key: string, v: string) {
    const next = pairs.map(p => ({ ...p }));
    (next[i] as Record<string, string>)[key] = v;
    set(next);
  }
  function addPair() { set([...pairs, { label: '', [second]: '' }]); }
  function removePair(i: number) { const next = pairs.filter((_, j) => j !== i); set(next.length ? next : undefined); }
  function setLines(text: string, max: number) {
    const list = text.split('\n').map(s => s.trim()).filter(Boolean).slice(0, max);
    set(list.length ? list : undefined);
  }
  const pairValue = (p: Pair) => (second === 'query' ? p.query : p.url) ?? '';
  const str = (v: unknown) => (typeof v === 'string' ? v : '');
  const inputValue = (e: Event) => (e.currentTarget as HTMLInputElement).value;
  $: single = (value && typeof value === 'object' && !Array.isArray(value) ? value : {}) as Pair;
  function setSingle(key: 'label' | 'url', v: string) {
    const next = { ...single, [key]: v };
    set(next.label || next.url ? next : undefined);
  }
</script>

<div class="field">
  {#if f.kind === 'toggle'}
    <label class="check">
      <input type="checkbox" checked={value === undefined ? !!f.default : value === true}
             on:change={e => set(e.currentTarget.checked)} />
      {spec.label}
    </label>
  {:else}
    <span class="label">{spec.label}</span>
    {#if f.kind === 'source'}
      <SourceField label={spec.label} {value} on:change={e => set(e.detail)} />
    {:else if f.kind === 'filters'}
      <textarea rows="2" aria-label={spec.label} value={filtersToText(value)} on:change={e => set(filtersFromText(e.currentTarget.value))}></textarea>
    {:else if f.kind === 'items'}
      <ItemsField label={spec.label} item={f.item} max={f.max} fields={f.fields} {value} on:change={e => set(e.detail)} />
    {:else if f.kind === 'markdown'}
      <textarea rows="6" maxlength={f.max} value={str(value)} on:input={e => set(inputValue(e))}></textarea>
    {:else if f.kind === 'link'}
      <div class="pair two">
        <input type="text" aria-label="{spec.label} label" placeholder="Label" value={single.label ?? ''} on:input={e => setSingle('label', inputValue(e))} />
        <input type="text" aria-label="{spec.label} url" placeholder="/path or https://…" value={single.url ?? ''} on:input={e => setSingle('url', inputValue(e))} />
      </div>
    {:else if f.kind === 'text' && f.multiline}
      <textarea rows="2" maxlength={f.max} value={str(value)} on:input={e => set(inputValue(e))}></textarea>
    {:else if f.kind === 'text' || f.kind === 'image' || f.kind === 'url'}
      <input type={f.kind === 'text' ? 'text' : 'url'} maxlength={f.kind === 'text' ? f.max : 2000}
             placeholder={f.kind === 'image' ? 'https://…' : f.kind === 'url' ? '/cart or https://…' : ''}
             value={str(value)} on:input={e => set(inputValue(e))} />
    {:else if f.kind === 'lines'}
      <textarea rows="3" value={lines} on:change={e => setLines(e.currentTarget.value, f.max)}></textarea>
    {:else if f.kind === 'choice'}
      <select value={str(value) || f.default} on:change={e => set(e.currentTarget.value)}>
        {#each f.options as o}<option value={o.value}>{o.label}</option>{/each}
      </select>
    {:else if f.kind === 'number'}
      <input type="number" min={f.min} max={f.max} value={typeof value === 'number' ? value : f.default}
             on:change={e => set(Math.min(f.max, Math.max(f.min, Number(e.currentTarget.value) || f.default)))} />
    {:else if f.kind === 'links' || f.kind === 'chips'}
      {#each pairs as p, i}
        <div class="pair">
          <input type="text" aria-label="{spec.label} {i + 1} label" placeholder="Label" value={p.label}
                 on:input={e => setPair(i, 'label', inputValue(e))} />
          <input type="text" aria-label="{spec.label} {i + 1} {second}" placeholder={second === 'query' ? 'Search for…' : '/path or https://…'}
                 value={pairValue(p)} on:input={e => setPair(i, second, inputValue(e))} />
          <button type="button" class="x" aria-label="Remove" on:click={() => removePair(i)}>✕</button>
        </div>
      {/each}
      {#if pairs.length < f.max}<button type="button" class="add" on:click={addPair}>+ Add</button>{/if}
    {/if}
  {/if}
  {#if spec.hint}<span class="hint">{spec.hint}</span>{/if}
</div>

<style>
  .field  { display: flex; flex-direction: column; gap: 4px; }
  .label  { font-size: 11px; font-weight: 600; color: #374151; }
  .hint   { font-size: 11px; color: #9ca3af; }
  .check  { display: flex; align-items: center; gap: 6px; font-size: 12px; color: #374151; }
  input[type="text"], input[type="url"], input[type="number"], textarea, select {
    width: 100%; padding: 5px 8px; border: 1px solid #d1d5db; border-radius: 6px; font: inherit; font-size: 12px; box-sizing: border-box; }
  .pair   { display: grid; grid-template-columns: 1fr 1fr auto; gap: 4px; }
  .pair.two { grid-template-columns: 1fr 1fr; }
  .x, .add { border: none; background: none; font-size: 12px; color: #6366f1; cursor: pointer; padding: 2px 4px; }
  .add    { align-self: flex-start; }
</style>
