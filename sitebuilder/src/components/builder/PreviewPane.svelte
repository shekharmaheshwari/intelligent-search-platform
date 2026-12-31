<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  The live preview: the published page with the builder's unsaved changes, at desktop,
  tablet or mobile width. Clicking a section selects it for editing in the panel.
-->
<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { config, selectedId } from '../../lib/stores/builderStore.js';
  import { device, DEVICE_LABEL, DEVICE_WIDTH, type Device } from '../../lib/stores/previewStore.js';
  import { applyPdpEdit } from '../../lib/pdp/pdpController.js';
  import { readMessage, send, type FromPreview } from '../../lib/preview/previewProtocol.js';
  import { addBanner, bannerCount } from '../../lib/controller/bannerController.js';
  import { MAX_BANNERS } from '../../lib/banner/banner.js';
  import { pageKind, productTarget } from '../../lib/pdp/pdpStore.js';
  import { applyCartEdit } from '../../lib/cartpage/cartController.js';
  import { BREAKPOINT } from '../../lib/pdp/pdpResponsive.js';

  const DEVICES = Object.keys(DEVICE_LABEL) as Device[];
  const ICON: Record<Device, string> = { desktop: '🖥', tablet: '▭', mobile: '▯' };

  let frame: HTMLIFrameElement;
  let ready = false;
  let areaW = 0, areaH = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;

  // The device's width, scaled down when the preview area is narrower than it.
  // A product page on desktop is drawn wider than its tablet breakpoint, so
  // its tablet and mobile looks don't show there.
  $: designing = !!$productTarget || cartOn;
  $: cartOn = $pageKind === 'cart';
  $: width = DEVICE_WIDTH[$device] ?? Math.max(designing ? BREAKPOINT.tablet + 16 : 320, areaW - 32);
  $: scale = areaW ? Math.min(1, (areaW - 32) / width) : 1;
  $: height = areaH ? (areaH - 32) / scale : 800;

  // Changes reach the preview a moment after typing stops.
  $: if (ready) { clearTimeout(timer); const c = $config; timer = setTimeout(() => send(frame?.contentWindow, { type: 'isp-preview:config', config: c }), 120); }
  $: if (ready) send(frame?.contentWindow, { type: 'isp-preview:selected', id: $selectedId });
  $: if (ready) send(frame?.contentWindow, { type: 'isp-preview:product', target: $productTarget });
  $: if (ready) send(frame?.contentWindow, { type: 'isp-preview:cart', on: cartOn });

  function onMessage(e: MessageEvent) {
    const msg = readMessage<FromPreview>(e, frame?.contentWindow);
    if (!msg) return;
    if (msg.type === 'isp-preview:ready') {
      ready = true;
      send(frame.contentWindow, { type: 'isp-preview:config', config: $config });
      send(frame.contentWindow, { type: 'isp-preview:selected', id: $selectedId });
      send(frame.contentWindow, { type: 'isp-preview:product', target: $productTarget });
      send(frame.contentWindow, { type: 'isp-preview:cart', on: cartOn });
    }
    if (msg.type === 'isp-preview:select') selectedId.set(msg.id);
    if (msg.type === 'isp-preview:pdp-edit') applyPdpEdit(msg.indexId, msg.edit);
    if (msg.type === 'isp-preview:cart-edit') applyCartEdit(msg.edit);
  }

  onMount(() => window.addEventListener('message', onMessage));
  onDestroy(() => { clearTimeout(timer); if (typeof window !== 'undefined') window.removeEventListener('message', onMessage); });
</script>

<div class="preview">
  <div class="toolbar">
    <div class="devices" role="group" aria-label="Preview size">
      {#each DEVICES as d}
        <button class:on={$device === d} aria-pressed={$device === d} on:click={() => device.set(d)}
                title="{DEVICE_LABEL[d]}{DEVICE_WIDTH[d] ? ` (${DEVICE_WIDTH[d]}px)` : ''}">
          <span aria-hidden="true">{ICON[d]}</span> {DEVICE_LABEL[d]}
        </button>
      {/each}
    </div>
    <span class="hint">{designing ? "Drag components onto any cell, or back to the list to remove them. ⚙ sets spacing, size and colours. Drag the bar between cells to resize." : "Click a section to edit it. Changes show here before you publish."}</span>
    {#if !designing}<button class="add" on:click={() => addBanner()} disabled={bannerCount($config.blocks) >= MAX_BANNERS}>+ Add banner</button>{/if}
  </div>

  <div class="area" bind:clientWidth={areaW} bind:clientHeight={areaH}>
    <div class="device" style="width:{width * scale}px; height:{height * scale}px">
      <iframe bind:this={frame} src="/preview" title="Page preview ({DEVICE_LABEL[$device]})"
              style="width:{width}px; height:{height}px; transform:scale({scale})"></iframe>
    </div>
  </div>
</div>

<style>
  .preview  { flex: 1; display: flex; flex-direction: column; min-width: 0; background: #f3f4f6; }
  .toolbar  { display: flex; align-items: center; gap: 12px; padding: 8px 16px; background: #fff; border-bottom: 1px solid #e5e7eb; }
  .devices  { display: flex; border: 1px solid #d1d5db; border-radius: 6px; overflow: hidden; }
  .devices button { padding: 5px 10px; border: none; border-right: 1px solid #e5e7eb; background: #fff; font-size: 12px; cursor: pointer; color: #374151; }
  .devices button:last-child { border-right: none; }
  .devices button.on { background: #eef2ff; color: #4338ca; font-weight: 600; }
  .hint     { flex: 1; font-size: 12px; color: #9ca3af; }
  .add      { padding: 5px 12px; border: 1px dashed #a5b4fc; border-radius: 6px; background: #eef2ff; color: #4338ca; font-size: 12px; font-weight: 600; cursor: pointer; }
  .add:disabled { opacity: .5; cursor: default; }
  .area     { flex: 1; overflow: auto; padding: 16px; display: flex; justify-content: center; align-items: flex-start; }
  .device   { flex-shrink: 0; }
  iframe    { display: block; border: 1px solid #e5e7eb; border-radius: 8px; background: #fff; transform-origin: 0 0;
              box-shadow: 0 2px 12px #0000000f; }
</style>
