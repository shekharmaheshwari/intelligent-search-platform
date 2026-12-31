<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The settings window a ⚙ in the preview opens, for a row, a cell or a
  component (product and cart pages): spacing, alignment, size and colours.
  Changes show at once. Desktop, Tablet and Mobile tabs: tablet and mobile
  change only what they set; picking a tab shows the preview at that size.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import PdpLookField from '../pdp/PdpLookField.svelte';
  import { LOOK_FIELDS, shownFor, valuesFor, type LookDevice } from '../../../lib/layout/layoutLook.js';
  import { device, DEVICE_LABEL, type Device } from '../../../lib/stores/previewStore.js';
  import type { LayoutLook, LookRef } from '../../../lib/layout/layoutTypes.js';

  /** What the ⚙ opened; null = closed. */
  export let target: LookRef | null;
  /** Its whole look (desktop values plus tablet/mobile changes). */
  export let full: LayoutLook = {};
  /** E.g. "Row 2" or "Order summary". */
  export let title = '';

  const dispatch = createEventDispatcher<{ change: { patch: Partial<LayoutLook>; device: LookDevice }; close: void }>();
  const DEVICES = Object.keys(DEVICE_LABEL) as Device[];
  const BIGGER: Record<Device, string> = { desktop: 'theme', tablet: 'desktop', mobile: 'tablet' };
  $: look = valuesFor(full, $device);
  $: shown = shownFor(full, $device);
  $: fields = target ? LOOK_FIELDS[target.kind] : [];

  const close = () => dispatch('close');
  const change = (patch: Partial<LayoutLook>) => target && dispatch('change', { patch, device: $device });
  const reset = () => change(Object.fromEntries(fields.map(k => [k, undefined])));
  const changed = (d: Device) => d !== 'desktop' && Object.keys(full[d] ?? {}).length > 0;
  const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape' && target) close(); };
</script>

<svelte:window on:keydown={onKey} />

{#if target}
  <div class="backdrop" role="presentation" on:click|self={close}>
    <div class="modal" role="dialog" aria-modal="true" aria-labelledby="pdp-look-title">
      <header>
        <h2 id="pdp-look-title">{title} <span>settings</span></h2>
        <button type="button" class="close" aria-label="Close settings" on:click={close}>✕</button>
      </header>
      <div class="tabs" role="tablist" aria-label="Device">
        {#each DEVICES as d}
          <button type="button" role="tab" aria-selected={$device === d} class:on={$device === d} on:click={() => device.set(d)}>
            {DEVICE_LABEL[d]}{#if changed(d)}<span class="dot" title="Has its own settings">•</span>{/if}
          </button>
        {/each}
      </div>
      <div class="body" role="tabpanel">
        {#if $device !== 'desktop'}<p class="note">Only what you set here changes on {DEVICE_LABEL[$device].toLowerCase()}; the rest is the same as {BIGGER[$device]}.</p>{/if}
        {#each fields as key (key)}
          <PdpLookField {key} {look} {shown} change={$device !== 'desktop'} inherits={BIGGER[$device]} on:change={e => change(e.detail)} />
        {/each}
      </div>
      <footer>
        <button type="button" on:click={reset}>{$device === 'desktop' ? 'Reset to theme' : `Same as ${BIGGER[$device]}`}</button>
        <button type="button" class="done" on:click={close}>Done</button>
      </footer>
    </div>
  </div>
{/if}

<style>
  .backdrop { position: fixed; inset: 0; z-index: 1000; background: rgba(17, 24, 39, .25); display: flex; align-items: flex-start; justify-content: flex-end; padding: 70px 320px 0 0; }
  .modal { width: 320px; max-height: calc(100vh - 100px); display: flex; flex-direction: column; background: #fff; border-radius: 12px;
           box-shadow: 0 20px 50px rgba(17, 24, 39, .25); font-family: system-ui, sans-serif; }
  header { display: flex; align-items: center; justify-content: space-between; padding: 14px 16px; border-bottom: 1px solid #e5e7eb; }
  h2 { margin: 0; font-size: 14px; color: #111827; }
  h2 span { font-weight: 400; color: #6b7280; }
  .close { border: 0; background: none; font-size: 14px; cursor: pointer; color: #6b7280; }
  .tabs { display: flex; gap: 4px; padding: 10px 16px 0; }
  .tabs button { flex: 1; padding: 6px 8px; border: 1px solid #e5e7eb; border-radius: 6px; background: #fff; font-size: 12px; cursor: pointer; color: #374151; }
  .tabs button.on { background: #eef2ff; border-color: #c7d2fe; color: #4338ca; font-weight: 600; }
  .dot { margin-left: 4px; color: #6366f1; }
  .note { margin: 0; font-size: 11px; color: #6b7280; }
  .body { padding: 14px 16px; display: flex; flex-direction: column; gap: 14px; overflow-y: auto; }
  footer { display: flex; justify-content: space-between; padding: 12px 16px; border-top: 1px solid #e5e7eb; }
  footer button { padding: 7px 12px; border: 1px solid #d1d5db; border-radius: 6px; background: #fff; font-size: 12px; cursor: pointer; }
  .done { background: #6366f1 !important; border-color: #6366f1 !important; color: #fff; }
</style>
