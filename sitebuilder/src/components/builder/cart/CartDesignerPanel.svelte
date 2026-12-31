<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Right-hand panel while designing the cart page: the grid, the components
  that go in it, their texts, header/footer, checkout status and the cart
  page's own CSS. The preview shows a sample cart.
-->
<script lang="ts">
  import CartGridSettings from './CartGridSettings.svelte';
  import CartComponentPalette from './CartComponentPalette.svelte';
  import CartComponentOptions from './CartComponentOptions.svelte';
  import CheckoutSettings from './CheckoutSettings.svelte';
  import { features } from '../../../lib/features/featureStore.js';
  import LookModal from '../layout/LookModal.svelte';
  import CustomCssPanel from '../CustomCssPanel.svelte';
  import { savedPageId } from '../../../lib/stores/builderStore.js';
  import { cartLookTarget, cartPageDesign } from '../../../lib/cartpage/cartPageStore.js';
  import { patchCartDesign, resetCartDesign, setCartLookFor } from '../../../lib/cartpage/cartController.js';
  import { defaultCartDesign } from '../../../lib/cartpage/cartDesign.js';
  import { cartComponentLabel } from '../../../lib/cartpage/cartTypes.js';
  import { lookOf } from '../../../lib/layout/layoutLook.js';
  import type { CartPageDesign } from '../../../lib/cartpage/cartTypes.js';
  import type { LayoutLook, LookRef } from '../../../lib/layout/layoutTypes.js';

  $: design = $cartPageDesign;
  $: target = $cartLookTarget;
  $: full = target ? current(design, target) : {};
  $: title = !target ? '' : target.kind === 'row' ? `Row ${target.row + 1}`
    : target.kind === 'cell' ? `Row ${target.row + 1} · Cell ${target.cell + 1}` : cartComponentLabel(target.id);
  // The row or cell went away: nothing to edit.
  $: if (target && target.kind !== 'item' && !(target.kind === 'row' ? design.rows[target.row] : design.rows[target.row]?.cells[target.cell])) cartLookTarget.set(null);

  function current(d: CartPageDesign, t: LookRef): LayoutLook {
    if (t.kind === 'item') return d.looks?.[t.id] ?? {};
    const r = d.rows[t.row];
    return lookOf(t.kind === 'row' ? r : r?.cells[t.cell]);
  }
</script>

<aside class="panel" aria-label="Cart page design">
  <div class="header">Cart page</div>
  <div class="body">
    <p class="hint">Shoppers reach it from the cart icon ("View cart"). The preview shows a sample cart.</p>
    <CartGridSettings {design} />
    <CartComponentPalette {design} />
    <CartComponentOptions options={design.options} />
    <div class="group">
      <span class="group-label">Header and footer</span>
      <label class="check"><input type="checkbox" checked={design.header} on:change={e => patchCartDesign({ header: e.currentTarget.checked })} /> Search page header</label>
      <label class="check"><input type="checkbox" checked={design.footer} on:change={e => patchCartDesign({ footer: e.currentTarget.checked })} /> Footer</label>
    </div>
    {#if $features.commerce}<CheckoutSettings pageId={$savedPageId} />{/if}
    <CustomCssPanel target="cart" />
    <button type="button" class="reset" on:click={() => resetCartDesign(defaultCartDesign())}>Reset to the default layout</button>
  </div>
</aside>

<LookModal {target} {full} {title} on:close={() => cartLookTarget.set(null)}
           on:change={e => target && setCartLookFor(target, e.detail.patch, e.detail.device)} />

<style>
  .panel   { width: 300px; flex-shrink: 0; border-left: 1px solid #e5e7eb; display: flex; flex-direction: column; background: #fafafa; }
  .header  { padding: 14px 16px; font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .06em;
             color: #6b7280; border-bottom: 1px solid #e5e7eb; }
  .body    { flex: 1; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 16px; }
  .group   { display: flex; flex-direction: column; gap: 6px; }
  label { font-size: 12px; font-weight: 600; color: #374151; }
  .hint    { font-weight: 400; font-size: 11px; color: #6b7280; line-height: 1.4; }
  .group-label { font-size: 12px; font-weight: 700; color: #374151; }
  .check { display: flex; gap: 8px; align-items: center; font-size: 12px; font-weight: 400; color: #374151; cursor: pointer; }
  .check input { accent-color: #6366f1; }
  .reset { padding: 7px 10px; border: 1px solid #d1d5db; border-radius: 6px; background: #fff; font-size: 12px; cursor: pointer; color: #b91c1c; }
</style>
