<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  "Add to cart" on a product card or quick view. ISP prices the item from the
  index, so only the page, index and document ids are sent.
-->
<script lang="ts">
  import { addToCart, cartOpen } from '../../lib/cart/cartStore.js';

  export let pageId: string;
  export let indexId: string;
  export let docId: string;
  export let disabled = false;
  /** Builder preview: drawn as live but never adds to a real cart. */
  export let preview = false;

  let state: 'idle' | 'adding' | 'added' = 'idle';
  let error = '';

  async function add(e: MouseEvent) {
    // Cards are links: adding must not open the product or the quick view.
    e.preventDefault();
    e.stopPropagation();
    if (preview || state === 'adding') return;
    state = 'adding'; error = '';
    try {
      await addToCart({ page_id: pageId, index_id: indexId, doc_id: docId, quantity: 1 });
      state = 'added';
      cartOpen.set(true);
      setTimeout(() => { state = 'idle'; }, 1500);
    } catch (err) {
      state = 'idle';
      error = err instanceof Error ? err.message : 'Could not add to cart';
    }
  }
</script>

<button type="button" class="add-cart" on:click={add} disabled={disabled || (!preview && (!pageId || !indexId || !docId))}
        aria-live="polite">
  {state === 'adding' ? 'Adding…' : state === 'added' ? '✓ Added' : 'Add to cart'}
</button>
{#if error}<p class="add-cart-err" role="alert">{error}</p>{/if}

<style>
  .add-cart {
    width: 100%; margin-top: 10px; padding: 8px 12px;
    border: none; border-radius: var(--radius-btn, 8px);
    background: var(--accent, #6366f1); color: var(--accent-fg, #fff);
    font: inherit; font-size: 13px; font-weight: 600; cursor: pointer;
    transition: filter 0.15s;
  }
  .add-cart:hover:not(:disabled) { filter: brightness(1.08); }
  .add-cart:disabled { opacity: 0.45; cursor: not-allowed; }
  .add-cart-err { margin: 6px 0 0; font-size: 11px; color: #b91c1c; }
</style>
