<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  One box in a product page cell, drawing its items top to bottom. In the
  builder preview (editable) every item can be dragged to any box.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import AddToCartButton from '../AddToCartButton.svelte';
  import PdpFieldView from './PdpFieldView.svelte';
  import PdpGallery from './PdpGallery.svelte';
  import PdpTrail from './PdpTrail.svelte';
  import PdpItemTools from './PdpItemTools.svelte';
  import { lookCss } from '../../../lib/pdp/pdpLook.js';
  import { itemLookId } from '../../../lib/pdp/pdpResponsive.js';
  import type { Crumb } from '../../../lib/pdp/pdpLinks.js';
  import { labelOf } from '../../../lib/pdp/pdpDesign.js';
  import { cellBlocks } from '../../../lib/pdp/pdpBlocks.js';
  import { dragItem, dropTarget } from '../../../lib/pdp/pdpDnd.js';
  import { asText } from '../../../lib/pdp/pdpValues.js';
  import { BACK_ITEM, CART_ITEM, CRUMBS_ITEM, type PdpBox, type PdpLook, type PdpPlacement } from '../../../lib/pdp/pdpTypes.js';

  export let box: PdpBox;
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
  /** Components' looks, by id. */
  export let looks: Record<string, PdpLook> = {};

  /** ids: what was dropped (a gallery moves all its image fields); before: the item it lands above. */
  const dispatch = createEventDispatcher<{ drop: { ids: string[]; before: string | null }; remove: string[]; settings: string }>();

  $: blocks = cellBlocks(box.items, fields, product, { cart, placeholders: editable });
  $: docId = String(product.id ?? '');
  const label = (id: string) => { const f = fields.get(id); return f ? labelOf(f, labels) : id; };
  // Reactive, so the styles update when looks change (a plain function would only run once).
  $: look = (id: string) => lookCss(looks[id], 'item') || undefined;
  const groupOf = (id: string) => blocks.find(b => b.kind === 'gallery' && b.ids.includes(id));

  function dropped(id: string, before: string | null) {
    const g = groupOf(id);
    dispatch('drop', { ids: g && g.kind === 'gallery' ? g.ids : [id], before });
  }
</script>

<div class="pdp-box align-{box.align ?? 'start'}" class:boxed={box.boxed} class:editing={editable}
     use:dropTarget={{ kind: 'field', on: editable, onDrop: dropped }}>
  {#each blocks as b, i (b.kind === 'cart' ? CART_ITEM : b.kind === 'back' ? BACK_ITEM : b.kind === 'crumbs' ? CRUMBS_ITEM : b.kind === 'field' || b.kind === 'missing' ? b.id : `${b.kind}:${b.ids[0]}`)}
    {#if b.kind === 'gallery'}
      <div class="pdp-item" style={look(b.ids[0])} data-pdp-look={itemLookId(b.ids[0])} use:dragItem={{ kind: 'field', id: b.ids[0], on: editable }}>
        <PdpGallery urls={b.urls} {title} />
        {#if editable}<PdpItemTools name="image gallery" on:remove={() => dispatch('remove', b.ids)} on:settings={() => dispatch('settings', b.ids[0])} />{/if}
      </div>
    {:else if b.kind === 'specs'}
      <table class="pdp-specs">
        <caption>Specifications</caption>
        <tbody>
          {#each b.ids as id (id)}
            <tr data-field={id} style={look(id)} data-pdp-look={itemLookId(id)} use:dragItem={{ kind: 'field', id, on: editable }}>
              <th scope="row">{label(id)}</th><td>{asText(product[id])}</td>
              {#if editable}<td class="pdp-x-cell"><PdpItemTools inline name={label(id)} on:remove={() => dispatch('remove', [id])} on:settings={() => dispatch('settings', id)} /></td>{/if}
            </tr>
          {/each}
        </tbody>
      </table>
    {:else if b.kind === 'cart'}
      <div class="pdp-item pdp-cart" style={look(CART_ITEM)} data-pdp-look={itemLookId(CART_ITEM)} class:sticky={stickyCart} use:dragItem={{ kind: 'field', id: CART_ITEM, on: editable }}>
        <AddToCartButton {pageId} {indexId} {docId} disabled={soldOut} preview={!pageId} />
        {#if editable}<PdpItemTools name="Add to cart" on:remove={() => dispatch('remove', [CART_ITEM])} on:settings={() => dispatch('settings', CART_ITEM)} />{/if}
      </div>
    {:else if b.kind === 'back' || b.kind === 'crumbs'}
      {@const id = b.kind === 'back' ? BACK_ITEM : CRUMBS_ITEM}
      <div class="pdp-item pdp-nav-item" style={look(id)} data-pdp-look={itemLookId(id)} use:dragItem={{ kind: 'field', id, on: editable }}>
        <PdpTrail kind={b.kind} {backHref} {crumbs} {title} />
        {#if editable}<PdpItemTools name={b.kind === 'back' ? 'Back link' : 'Breadcrumb'} on:remove={() => dispatch('remove', [id])} on:settings={() => dispatch('settings', id)} />{/if}
      </div>
    {:else if b.kind === 'missing'}
      <div class="pdp-item missing" style={look(b.id)} data-pdp-look={itemLookId(b.id)} use:dragItem={{ kind: 'field', id: b.id, on: editable }}>{b.id === CART_ITEM ? 'Add to cart · off for this page, so shoppers don’t see it' : `${label(b.id)} · no value for this product`}
        {#if editable}<PdpItemTools name={label(b.id)} on:remove={() => dispatch('remove', [b.id])} on:settings={() => dispatch('settings', b.id)} />{/if}</div>
    {:else}
      {@const f = fields.get(b.id)}
      {#if f}
        <div class="pdp-item" style={look(b.id)} data-pdp-look={itemLookId(b.id)} use:dragItem={{ kind: 'field', id: b.id, on: editable }}>
          <PdpFieldView name={f.name} style={f.style} label={labelOf(f, labels)} value={product[f.name]} />
          {#if editable}<PdpItemTools name={label(b.id)} on:remove={() => dispatch('remove', [b.id])} on:settings={() => dispatch('settings', b.id)} />{/if}
        </div>
      {/if}
    {/if}
  {/each}
  {#if editable && !blocks.length}<p class="empty">Drop anything here</p>{/if}
</div>

<style>
  .pdp-box { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
  .align-center { text-align: center; align-items: center; --pdp-align: center; }
  .align-end { text-align: right; align-items: flex-end; --pdp-align: flex-end; }
  .align-center > .pdp-item, .align-end > .pdp-item { max-width: 100%; }
  .editing .pdp-nav-item { padding-right: 54px; }
  .boxed { padding: 18px; border: 1px solid var(--border, #e5e7eb); border-radius: var(--radius-card, 12px); background: var(--surface, #fff); }
  .editing { outline: 1px dashed #d5d9f5; outline-offset: 6px; border-radius: 6px; min-height: 60px; }
  .editing.boxed { border-radius: var(--radius-card, 12px); }
  :global(.pdp-drop).editing { outline: 2px dashed #6366f1; background: rgba(99, 102, 241, 0.05); }
  .editing .pdp-item, .editing .pdp-specs tr { cursor: grab; border-radius: 4px; }
  .editing .pdp-item:hover, .editing .pdp-specs tr:hover { box-shadow: 0 0 0 1px #c7d2fe; }
  :global(.pdp-dragging) { opacity: 0.4; }
  .editing .pdp-item { position: relative; }
  .pdp-x-cell { width: 52px; position: relative; padding: 0 !important; border-bottom: 1px solid var(--border, #e5e7eb); }
  .pdp-cart :global(.add-cart) { width: 100%; min-height: 46px; font-size: var(--pdp-font-size, 15px); margin-top: 0; }
  .missing { font: 12px system-ui, sans-serif; color: #6b7280; padding: 8px 10px; border: 1px dashed #d1d5db; border-radius: 6px; }
  .empty { margin: 0; font: 12px system-ui, sans-serif; color: #6b7280; padding: 18px; text-align: center; }
  .pdp-specs { border-collapse: collapse; width: 100%; }
  .pdp-specs caption { text-align: left; font-size: 16px; font-weight: 700; margin-bottom: 6px; }
  .pdp-specs th, .pdp-specs td { text-align: left; padding: 9px 0; border-bottom: 1px solid var(--border, #e5e7eb); font-size: var(--pdp-font-size, 14px); vertical-align: top; }
  .pdp-specs th { width: 40%; color: var(--text-muted, #6b7280); font-weight: 500; padding-right: 16px; }
  @media (max-width: 720px) {
    .sticky { position: sticky; bottom: 0; background: var(--surface, #fff); padding: 8px 0; z-index: 2; }
  }
</style>
