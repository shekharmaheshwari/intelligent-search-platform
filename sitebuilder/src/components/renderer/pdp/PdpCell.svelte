<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  One cell of the product page grid: its boxes stacked top to bottom. Drops and
  removals from a box are passed up with the box they happened in.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import PdpBox from './PdpBox.svelte';
  import type { PdpCell, PdpLook, PdpPlacement } from '../../../lib/pdp/pdpTypes.js';
  import type { Crumb } from '../../../lib/pdp/pdpLinks.js';

  export let cell: PdpCell;
  export let fields: Map<string, PdpPlacement>;
  export let product: Record<string, unknown>;
  export let labels: Record<string, string> = {};
  export let title = '';
  export let editable = false;
  export let cart = true;
  export let stickyCart = false;
  export let pageId = '';
  export let indexId = '';
  export let soldOut = false;
  export let backHref = '';
  export let crumbs: Crumb[] = [];
  export let looks: Record<string, PdpLook> = {};

  const dispatch = createEventDispatcher<{ drop: { box: number; ids: string[]; before: string | null }; remove: string[] }>();
</script>

<div class="pdp-cell">
  {#each cell.boxes as box, bi (bi)}
    <PdpBox {box} {fields} {product} {labels} {title} {editable} {cart} {stickyCart} {pageId} {indexId} {soldOut} {backHref} {crumbs} {looks}
            on:drop={e => dispatch('drop', { box: bi, ...e.detail })} on:remove on:settings />
  {/each}
</div>

<style>
  .pdp-cell { display: flex; flex-direction: column; gap: 24px; min-width: 0; }
</style>
