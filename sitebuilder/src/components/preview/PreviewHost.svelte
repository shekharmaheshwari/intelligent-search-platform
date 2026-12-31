<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  Inside the builder's preview iframe: the published page, drawn from the builder's
  unsaved config. Clicking a section selects it in the builder; links don't leave the preview.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import SearchPage from '../renderer/SearchPage.svelte';
  import ProductPreview from './ProductPreview.svelte';
  import CartPreview from './CartPreview.svelte';
  import type { PageConfig } from '../../lib/types.js';
  import { readMessage, searchKey, send, type ProductTarget, type ToPreview } from '../../lib/preview/previewProtocol.js';
  import { setPreviewMode } from '../../lib/preview/previewMode.js';
  import { fontHref, safeColor } from '../../lib/helpers/themeHelper.js';

  // Searches in the preview are the page creator's: keep them out of analytics.
  setPreviewMode(true);

  let config: PageConfig | null = null;
  let selected: string | null = null;
  let product: ProductTarget = null;
  let cartOn = false;

  $: key = config ? searchKey(config) : '';
  $: fontUrl = config ? fontHref(config.theme?.font) : null;
  $: if (config && typeof document !== 'undefined') document.body.style.background = safeColor(config.theme?.background, '#f7f7f9');
  $: selectedCss = selected
    ? `<style>[data-isp-block="${CSS.escape(selected)}"] { outline: 2px solid #6366f1; outline-offset: -2px; }</style>` : '';

  function onMessage(e: MessageEvent) {
    const msg = readMessage<ToPreview>(e, window.parent);
    if (!msg) return;
    if (msg.type === 'isp-preview:config') config = msg.config;
    if (msg.type === 'isp-preview:product') product = msg.target;
    if (msg.type === 'isp-preview:cart') cartOn = msg.on;
    if (msg.type === 'isp-preview:selected' && msg.id !== selected) {
      selected = msg.id;
      if (selected) document.querySelector(`[data-isp-block="${CSS.escape(selected)}"]`)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }
  }

  function onClick(e: MouseEvent) {
    const target = e.target as Element | null;
    const link = target?.closest('a[href]') as HTMLAnchorElement | null;
    if (link && !link.getAttribute('href')!.startsWith('#')) e.preventDefault();
    const id = target?.closest('[data-isp-block]')?.getAttribute('data-isp-block');
    if (id) { selected = id; send(window.parent, { type: 'isp-preview:select', id }); }
  }

  onMount(() => {
    window.addEventListener('message', onMessage);
    document.addEventListener('click', onClick, true);
    send(window.parent, { type: 'isp-preview:ready' });
    return () => {
      window.removeEventListener('message', onMessage);
      document.removeEventListener('click', onClick, true);
    };
  });
</script>

<svelte:head>
  {#if fontUrl}<link rel="stylesheet" href={fontUrl} />{/if}
</svelte:head>

{@html '<style>[data-isp-block] { cursor: pointer; } [data-isp-block]:hover { outline: 1px dashed #a5b4fc; outline-offset: -1px; }</style>'}
{@html selectedCss}

{#if config && cartOn}
  <CartPreview {config} />
{:else if config && product}
  <ProductPreview {config} indexId={product.indexId} docId={product.docId} />
{:else if config}
  {#key key}<SearchPage {config} />{/key}
{:else}
  <p class="waiting">Loading preview…</p>
{/if}

<style>
  .waiting { padding: 40px; color: #9ca3af; font: 14px system-ui, sans-serif; }
</style>
