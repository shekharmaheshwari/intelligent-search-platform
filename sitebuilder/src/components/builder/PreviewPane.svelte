<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Live preview of the draft page in an iframe (/preview): the real published
  renderer, with layout, variants, theme and compiled custom CSS. The iframe is
  a separate document, so page CSS can't touch the builder UI.
-->
<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { config, selectedId } from '../../lib/stores/builderStore.js';
  import { PREVIEW_ACTION, PREVIEW_FOCUS, PREVIEW_MESSAGE, PREVIEW_PATH, PREVIEW_READY, PREVIEW_SELECT } from '../../lib/preview/previewProtocol.js';
  import { sites } from '../../lib/controller/pageSiteController.js';
  import { selectedSection, topLevelOf } from '../../lib/stores/sectionFocusStore.js';
  import { runPageAction, toolsFor } from '../../lib/controller/pageEditController.js';
  import { typeLabel } from '../../lib/layout/fields.js';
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

  $: sharedTypes = ($sites.find(x => x.id === $config.site_id)?.config.shared ?? []).map(s => s.type);
  $: if (ready) frame?.contentWindow?.postMessage({ type: PREVIEW_FOCUS, id: $selectedSection, tools: toolsFor($config, $selectedSection, sharedTypes) },
                                                  window.location.origin);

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
  // A section clicked on the page opens in the panel; the site's shared ones aren't this page's to edit.
  let sharedNote = '';
  $: if ($selectedSection) sharedNote = '';
  function onSelect(id: string) {
    if (topLevelOf($config.layout?.sections ?? [], id)) { selectedId.set(null); selectedSection.set(id); return; }
    const site = $sites.find(x => x.id === $config.site_id);
    const shared = site?.config.shared.find(s => s.id === id);
    if (!shared) return;
    selectedSection.set(null);
    sharedNote = `${typeLabel(shared.type)} is shared by every page in ${site?.config.name}, so it can’t be edited here.`;
  }

  function onMessage(e: MessageEvent) {
    if (e.origin !== window.location.origin || e.source !== frame?.contentWindow) return;
    if (e.data?.type === PREVIEW_READY) { ready = true; send(); }
    if (e.data?.type === PREVIEW_SELECT && typeof e.data.id === 'string') onSelect(e.data.id);
    if (e.data?.type === PREVIEW_ACTION && typeof e.data.id === 'string') runPageAction(e.data.id, e.data.change, q => confirm(q));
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
  {#if sharedNote}<p class="note" role="status">{sharedNote}</p>{/if}
  <div class="stage">
    <iframe bind:this={frame} src={PREVIEW_PATH} title="Page preview" style="width:{width}"></iframe>
  </div>
</div>

<style>
  .pane    { flex: 1; display: flex; flex-direction: column; min-width: 0; background: #eef0f4; }
  .devices { display: flex; justify-content: center; gap: 4px; padding: 8px; }
  .devices button { padding: 5px 12px; border: 1px solid #d1d5db; border-radius: 6px; background: #fff; font-size: 12px; cursor: pointer; }
  .devices .on { background: #6366f1; border-color: #6366f1; color: #fff; }
  .note    { margin: 0 12px 8px; padding: 6px 12px; border-radius: 6px; background: #eef2ff; color: #3730a3; font-size: 13px; text-align: center; }
  .stage   { flex: 1; display: flex; justify-content: center; overflow: auto; padding: 0 12px 12px; }
  iframe   { height: 100%; min-height: 600px; border: 1px solid #d1d5db; border-radius: 8px; background: #fff;
             transition: width 0.2s ease; max-width: 100%; }
</style>
