<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  One setting in the look window: a number (slider and box), a colour, or a
  choice. Clearing it goes back to the theme's default.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import { CHOICES, COLORS, NUMS } from '../../../lib/pdp/pdpLook.js';
  import type { PdpLook } from '../../../lib/pdp/pdpTypes.js';

  export let key: keyof typeof NUMS | keyof typeof COLORS | keyof typeof CHOICES;
  export let look: PdpLook;

  const dispatch = createEventDispatcher<{ change: Partial<PdpLook> }>();
  const set = (v: unknown) => dispatch('change', { [key]: v } as Partial<PdpLook>);
  const id = `look-${key}`;

  $: num = key in NUMS ? NUMS[key as keyof typeof NUMS] : null;
  $: color = key in COLORS ? COLORS[key as keyof typeof COLORS] : null;
  $: choice = key in CHOICES ? CHOICES[key as keyof typeof CHOICES] : null;
  $: value = (look as Record<string, unknown>)[key];
</script>

<div class="field">
  {#if num}
    <label for={id}>{num.label} <span class="unit">{num.unit}</span></label>
    <div class="row">
      <input type="range" min={num.min} max={num.max} step={num.step} value={Number(value ?? 0)}
             aria-label="{num.label} slider" on:input={e => set(Number(e.currentTarget.value))} />
      <input {id} type="number" min="0" max={num.max} step={num.step} value={Number(value ?? 0)}
             on:change={e => set(Number(e.currentTarget.value))} />
    </div>
  {:else if color}
    <label for={id}>{color.label}</label>
    <div class="row">
      <input {id} type="color" value={typeof value === 'string' ? value : '#ffffff'} on:input={e => set(e.currentTarget.value)} />
      <span class="hex">{value ?? 'Theme default'}</span>
      {#if value}<button type="button" on:click={() => set(undefined)}>Clear</button>{/if}
    </div>
  {:else if choice}
    <span class="label" id={id}>{choice.label}</span>
    <div class="seg" role="group" aria-labelledby={id}>
      {#each choice.options as o}
        {@const on = (value ?? 'start') === o.value}
        <button type="button" class:on aria-pressed={on} on:click={() => set(o.value === 'start' ? undefined : o.value)}>{o.label}</button>
      {/each}
    </div>
  {/if}
</div>

<style>
  .field { display: flex; flex-direction: column; gap: 4px; }
  label, .label { font-size: 12px; font-weight: 600; color: #374151; }
  .unit { font-weight: 400; color: #9ca3af; }
  .row { display: flex; align-items: center; gap: 8px; }
  input[type="range"] { flex: 1; accent-color: #6366f1; }
  input[type="number"] { width: 60px; padding: 4px 6px; border: 1px solid #d1d5db; border-radius: 6px; font-size: 12px; }
  input[type="color"] { width: 36px; height: 26px; padding: 0; border: 1px solid #d1d5db; border-radius: 6px; background: #fff; }
  .hex { flex: 1; font: 12px ui-monospace, Menlo, monospace; color: #6b7280; }
  button { padding: 4px 8px; border: 1px solid #d1d5db; border-radius: 6px; background: #fff; font-size: 11.5px; cursor: pointer; color: #374151; }
  .seg { display: inline-flex; border: 1px solid #d1d5db; border-radius: 6px; overflow: hidden; align-self: flex-start; }
  .seg button { border: 0; border-radius: 0; }
  .seg button + button { border-left: 1px solid #e5e7eb; }
  .seg button.on { background: #6366f1; color: #fff; }
</style>
