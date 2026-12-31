<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The cart page's texts and switches: title, button labels, empty-cart
  message, notice, product images, compact lines, sticky summary.
-->
<script lang="ts">
  import { setCartOptions } from '../../../lib/cartpage/cartController.js';
  import { LIMITS } from '../../../lib/cartpage/cartDesign.js';
  import type { CartPageOptions } from '../../../lib/cartpage/cartTypes.js';

  export let options: CartPageOptions;

  type TextKey = 'title' | 'checkout_label' | 'continue_label' | 'empty_text';
  const TEXTS: { key: TextKey; label: string }[] = [
    { key: 'title', label: 'Title' },
    { key: 'checkout_label', label: 'Checkout button' },
    { key: 'continue_label', label: 'Continue shopping link' },
    { key: 'empty_text', label: 'Empty cart message' },
  ];
  const SWITCHES: { key: 'show_images' | 'compact' | 'sticky_summary'; label: string }[] = [
    { key: 'show_images', label: 'Show product images' },
    { key: 'compact', label: 'Compact lines' },
    { key: 'sticky_summary', label: 'Keep the summary on screen (desktop)' },
  ];
  const val = (e: Event) => (e.currentTarget as HTMLInputElement | HTMLTextAreaElement).value;
</script>

<div class="group">
  <span class="group-label">Texts</span>
  {#each TEXTS as t (t.key)}
    <label class="field">{t.label}
      <input type="text" maxlength={LIMITS[t.key]} value={options[t.key]} on:input={e => setCartOptions({ [t.key]: val(e) })} />
    </label>
  {/each}
  <label class="field">Notice
    <textarea rows="3" maxlength={LIMITS.note} placeholder="e.g. Free returns within 30 days" value={options.note}
              on:input={e => setCartOptions({ note: val(e) })}></textarea>
  </label>
</div>

<div class="group">
  <span class="group-label">Options</span>
  {#each SWITCHES as s (s.key)}
    <label class="check"><input type="checkbox" checked={options[s.key]} on:change={e => setCartOptions({ [s.key]: e.currentTarget.checked })} /> {s.label}</label>
  {/each}
</div>

<style>
  .group { display: flex; flex-direction: column; gap: 8px; }
  .group-label { font-size: 12px; font-weight: 700; color: #374151; }
  .field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: #374151; }
  input[type="text"], textarea { padding: 7px 10px; border: 1px solid #d1d5db; border-radius: 6px; font: 12px inherit; font-family: inherit; background: #fff; color: #111; }
  textarea { resize: vertical; }
  .check { display: flex; gap: 8px; align-items: center; font-size: 12px; color: #374151; cursor: pointer; }
  .check input { accent-color: #6366f1; }
</style>
