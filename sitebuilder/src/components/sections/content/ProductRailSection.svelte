<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  product-rail: products from an ISP search (lib/rails/loadRails.ts), drawn with
  the results card. Variants row | carousel | grid; settings card (standard | image-only).
  Hidden when the search failed, timed out or found nothing.
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import type { CardConfig } from '../../../lib/types.js';
  import Block from '../parts/Block.svelte';
  import GenericProductCard from '../../renderer/GenericProductCard.svelte';
  import { rails } from '../../../lib/stores/railStore.js';
  import { pageView } from '../../../lib/stores/pageViewStore.js';
  import { PIPELINE_CARD } from '../../../lib/search/PipelineSearchProvider.js';
  import { str } from '../parts/content.js';
  export let section: Section;

  $: data = $rails[section.id];
  $: card = { ...PIPELINE_CARD, show_price: $pageView?.card.show_price ?? true,
              show_in_stock: $pageView?.card.show_in_stock ?? false } as CardConfig;
  $: layout = section.style.settings.card === 'image-only' ? 'image-only' as const : 'standard' as const;
  $: v = section.style.variant;
</script>

{#if data?.items.length}
  <Block {section} name="isp-product-rail">
    <div class="head">
      {#if str(section.content.title)}<h2 class="isp-product-rail__title">{str(section.content.title, 120)}</h2>{/if}
      {#if data.shopAll}<a class="all isp-product-rail__all" href={data.shopAll}>{str(section.content.shop_all, 40) || 'Shop all'} →</a>{/if}
    </div>
    <ul class="items" class:scroll={v !== 'grid'} class:carousel={v === 'carousel'}>
      {#each data.items as item (item.id)}
        <li><GenericProductCard {item} {card} accent={$pageView?.accent ?? '#6366f1'} {layout} /></li>
      {/each}
    </ul>
  </Block>
{/if}

<style>
  .head   { display:flex; align-items:baseline; justify-content:space-between; gap:16px; margin-bottom:18px; }
  h2      { margin:0; font-family:var(--font-heading, inherit); font-size:clamp(20px, 2.4vw, 28px); font-weight:800; }
  .all    { flex-shrink:0; font-weight:600; color:var(--accent); text-decoration:none; }
  .all:hover { text-decoration:underline; }
  .items  { display:grid; grid-template-columns:repeat(4, minmax(0, 1fr)); gap:var(--gap); margin:0; padding:0; list-style:none; }
  .scroll { display:flex; overflow-x:auto; scrollbar-width:thin; padding-bottom:6px; }
  .scroll li { flex:0 0 calc((100% - 3 * var(--gap)) / 4); min-width:180px; }
  .carousel { scroll-snap-type:x mandatory; }
  .carousel li { scroll-snap-align:start; }
  @media (max-width:900px) { .items:not(.scroll) { grid-template-columns:repeat(2, minmax(0, 1fr)); } .scroll li { flex-basis:40%; } }
  @media (max-width:600px) { .scroll li { flex-basis:70%; } }
</style>
