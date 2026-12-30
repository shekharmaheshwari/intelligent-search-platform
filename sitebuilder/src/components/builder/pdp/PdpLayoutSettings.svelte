<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Product page switches: Add to cart on the page (the same setting as the
  search page's), the search page's header and footer, and a cart that stays
  on screen on phones.
-->
<script lang="ts">
  import { CART_ITEM, type PdpDesign } from '../../../lib/pdp/pdpTypes.js';
  import { patchDesign } from '../../../lib/pdp/pdpController.js';
  import { config, patchFeatures } from '../../../lib/stores/builderStore.js';
  import { cellOf } from '../../../lib/pdp/pdpGrid.js';

  export let design: PdpDesign;

  $: hasCart = !!cellOf(design.rows, CART_ITEM);
</script>

<div class="group">
  <label class="check"><input type="checkbox" checked={$config.features.add_to_cart}
         on:change={e => patchFeatures({ add_to_cart: e.currentTarget.checked })} /> Add to cart on this page</label>
  {#if hasCart && !$config.features.add_to_cart}
    <span class="hint">Add to cart is placed but off for this page, so shoppers don’t see it. Turn it on above.</span>
  {/if}
  <label class="check"><input type="checkbox" checked={design.header}
         on:change={e => patchDesign({ header: e.currentTarget.checked })} /> Header (same as the search page)</label>
  <label class="check"><input type="checkbox" checked={design.footer}
         on:change={e => patchDesign({ footer: e.currentTarget.checked })} /> Footer (same as the search page)</label>
  <label class="check"><input type="checkbox" checked={design.sticky_cart} disabled={!hasCart || !$config.features.add_to_cart}
         on:change={e => patchDesign({ sticky_cart: e.currentTarget.checked })} /> Keep Add to cart on screen on phones</label>
</div>

<style>
  .group { display: flex; flex-direction: column; gap: 8px; }
  .check { display: flex; align-items: center; gap: 8px; font-size: 12px; color: #374151; cursor: pointer; }
  .hint { font-size: 11px; color: #b45309; line-height: 1.4; }
  .check input { width: 15px; height: 15px; accent-color: #6366f1; }
</style>
