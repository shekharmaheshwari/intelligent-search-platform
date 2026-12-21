<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Live preview of the draft page in an iframe (/preview): the real published
  renderer, with layout, variants, theme and compiled custom CSS. The iframe is
  a separate document, so page CSS can't touch the builder UI.
-->
<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { config } from '../../lib/stores/builderStore.js';
  import { PREVIEW_MESSAGE, PREVIEW_PATH, PREVIEW_READY } from '../../lib/preview/previewProtocol.js';
  import { sites } from '../../lib/controller/pageSiteController.js';
  import { composeSitePage } from '../../lib/sites/compose.js';

  const DEVICES = [
    { key: 'desktop', label: 'Desktop', width: '100%' },
    { key: 'tablet',  label: 'Tablet',  width: '768px' },
    { key: 'mobile',  label: 'Mobile',  width: '375px' },
  ] as const;

  let device: (typeof DEVICES)[number]['key'] = 'desktop';
  let frame: HTMLIFrameElement;
  let ready = false;
  let timer: ReturnType<typeof setTimeout> | undefined;

  $: width = DEVICES.find(d => d.key === device)!.width;
  $: if (ready) schedule([$config, $sites]);

  function schedule(_: unknown) {
    clearTimeout(timer);
    timer = setTimeout(send, 120);
  }
  function send() {
    // Structured clone drops Svelte store proxies; JSON keeps it a plain config.
    // A page in a site is previewed as the site shows it (look and shared sections).
    const site = $sites.find(x => x.id === $config.site_id);
    const draft = site ? composeSitePage({ site, page: { config: $config } as any }) : $config;
    frame?.contentWindow?.postMessage({ type: PREVIEW_MESSAGE, config: JSON.parse(JSON.stringify(draft)) },
                                      window.location.origin);
  }
  function onMessage(e: MessageEvent) {
    if (e.origin !== window.location.origin || e.source !== frame?.contentWindow) return;
    if (e.data?.type === PREVIEW_READY) { ready = true; send(); }
  }

  onMount(() => window.addEventListener('message', onMessage));
  onDestroy(() => { window.removeEventListener('message', onMessage); clearTimeout(timer); });
</script>

<div class="pane">
  <div class="devices" role="radiogroup" aria-label="Preview width">
    {#each DEVICES as d}
      <button role="radio" aria-checked={device === d.key} class:on={device === d.key} on:click={() => (device = d.key)}>{d.label}</button>
    {/each}
  </div>
  <div class="stage">
    <iframe bind:this={frame} src={PREVIEW_PATH} title="Page preview" style="width:{width}"></iframe>
  </div>
</div>

<style>
  .pane    { flex: 1; display: flex; flex-direction: column; min-width: 0; background: #eef0f4; }
  .devices { display: flex; justify-content: center; gap: 4px; padding: 8px; }
  .devices button { padding: 5px 12px; border: 1px solid #d1d5db; border-radius: 6px; background: #fff; font-size: 12px; cursor: pointer; }
  .devices .on { background: #6366f1; border-color: #6366f1; color: #fff; }
  .stage   { flex: 1; display: flex; justify-content: center; overflow: auto; padding: 0 12px 12px; }
  iframe   { height: 100%; min-height: 600px; border: 1px solid #d1d5db; border-radius: 8px; background: #fff;
             transition: width 0.2s ease; max-width: 100%; }
</style>
