<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /**
   * Colour input: a picker swatch plus an editable hex code. Typed codes are
   * applied once valid (#rgb or #rrggbb); invalid text is flagged and reverts on blur.
   */
  import { createEventDispatcher } from 'svelte';

  export let value: string;
  export let label = '';

  const dispatch = createEventDispatcher<{ change: string }>();
  const HEX = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i;

  let text = value;
  let editing = false;
  $: if (!editing) text = value;
  $: invalid = !HEX.test(text.trim());

  /** <input type="color"> only takes #rrggbb. */
  function toSix(v: string): string {
    const m = HEX.exec((v ?? '').trim());
    if (!m) return '#000000';
    const h = m[1].length === 3 ? m[1].split('').map(c => c + c).join('') : m[1];
    return `#${h.toLowerCase()}`;
  }

  function onType(v: string) {
    text = v;
    if (HEX.test(v.trim())) dispatch('change', toSix(v));
  }
  function onBlur() {
    editing = false;
    text = value;                       // drop anything invalid
  }
</script>

<div class="color-field">
  {#if label}<span class="cf-label">{label}</span>{/if}
  <div class="cf-inputs" class:cf-invalid={invalid && editing}>
    <label class="cf-swatch" style="background:{toSix(value)}" title="Pick a colour">
      <input type="color" value={toSix(value)} aria-label={label ? `${label} colour picker` : 'Colour picker'}
             on:input={e => dispatch('change', e.currentTarget.value)} />
    </label>
    <input class="cf-hex" type="text" spellcheck="false" maxlength="7" value={text}
           aria-label={label ? `${label} hex code` : 'Hex colour code'} placeholder="#rrggbb"
           on:focus={() => (editing = true)} on:blur={onBlur}
           on:input={e => onType(e.currentTarget.value)}
           on:keydown={e => { if (e.key === 'Enter') e.currentTarget.blur(); }} />
  </div>
</div>

<style>
  .color-field { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .cf-label    { font-size: 12px; color: #6b7280; flex: none; }
  .cf-inputs   { display: flex; align-items: center; gap: 0; width: 118px; border: 1px solid #d1d5db; border-radius: 6px;
                 background: #fff; overflow: hidden; }
  .cf-inputs:focus-within { border-color: #6366f1; }
  .cf-invalid, .cf-invalid:focus-within { border-color: #dc2626; }
  .cf-swatch   { position: relative; flex: none; width: 28px; height: 28px; border-right: 1px solid #e5e7eb; cursor: pointer; }
  .cf-swatch input { position: absolute; inset: 0; width: 100%; height: 100%; opacity: 0; cursor: pointer; border: none; padding: 0; }
  .cf-hex      { flex: 1; min-width: 0; height: 28px; padding: 0 8px; border: none; outline: none; background: none;
                 font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; color: #111; text-transform: lowercase; }
</style>
