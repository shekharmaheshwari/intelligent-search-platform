<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Custom CSS / SCSS editor, for the page (for: 'page'), for its product pages
  only (for: 'pdp') or for its cart page only (for: 'cart'). Checked and compiled by ISP, scoped to this page.
-->
<script lang="ts">
  import { config } from '../../lib/stores/builderStore.js';
  import { pageCss } from '../../lib/controller/customCssController.js';
  import { EMPTY_CSS } from '../../lib/controller/cssEditor.js';
  import { pdpCss } from '../../lib/pdp/pdpCssController.js';
  import { pdpDesign } from '../../lib/pdp/pdpStore.js';
  import { cartCss } from '../../lib/cartpage/cartCssController.js';
  import { cartPageDesign } from '../../lib/cartpage/cartPageStore.js';
  import OptionButtons from './OptionButtons.svelte';

  /** Whose CSS this edits. */
  export let target: 'page' | 'pdp' | 'cart' = 'page';
  $: editor = target === 'pdp' ? pdpCss : target === 'cart' ? cartCss : pageCss;
  $: cssStatus = editor.status;
  $: cssProblems = editor.problems;
  const editCustomCss = (patch: Parameters<typeof pageCss.edit>[0]) => editor.edit(patch);

  const LANGS: { value: 'css' | 'scss'; label: string }[] = [{ value: 'css', label: 'CSS' }, { value: 'scss', label: 'SCSS' }];
  const PLACEHOLDER = `/* Example: */\n:root {\n  --accent: #2f6b3a;\n}`;

  $: css = (target === 'pdp' ? $pdpDesign.custom_css : target === 'cart' ? $cartPageDesign.custom_css : $config.custom_css) ?? EMPTY_CSS;
  $: status = { idle: '', compiling: 'Checking…', ok: 'Looks good — shows on the published page after Update', error: 'Not applied' }[$cssStatus];
</script>

<div class="divider"></div>
<span class="section-label">{target === 'pdp' ? 'Product page CSS' : target === 'cart' ? 'Cart page CSS' : 'Custom CSS'}</span>

<div class="field-group">
  <OptionButtons options={LANGS} value={css.lang} on:change={e => editCustomCss({ lang: e.detail === 'scss' ? 'scss' : 'css' })} />
  <textarea class="isp-css-editor" spellcheck="false" rows="10" placeholder={PLACEHOLDER}
            aria-label={target === 'pdp' ? 'Product page CSS' : target === 'cart' ? 'Cart page CSS' : 'Custom CSS'} value={css.source}
            on:input={e => editCustomCss({ source: e.currentTarget.value })}></textarea>
  {#if status}<span class="status" class:bad={$cssStatus === 'error'}>{status}</span>{/if}
  {#if $cssProblems.length}
    <ul class="problems" role="alert">
      {#each $cssProblems as p}
        <li>{#if p.line}<b>Line {p.line}{p.column ? `:${p.column}` : ''}</b> {/if}{p.message}</li>
      {/each}
    </ul>
  {/if}
  <span class="hint">
    {#if target === 'pdp'}Optional. Rules apply to product pages only{#if $config.pipeline_id} from this tab{/if}, after the page's custom CSS.
    Stable classes: .pdp-row, .pdp-cell, .pdp-box, .pdp-item, .pdp-specs, .isp-nav, .isp-footer.{/if}
    {#if target === 'cart'}Optional. Rules apply to the cart page only, after the page's custom CSS.
    Stable classes: .cart-page, .layout-row, .layout-cell, .layout-box, .layout-item, .cart-line, .cart-summary, .checkout-btn.{/if}
    Rules apply to this page only. Variables: --accent, --on-accent, --bg, --surface, --text,
    --text-muted, --border, --radius-card, --btn-radius, --content-max. External URLs and
    @import aren't allowed.
  </span>
</div>

<style>
  .divider       { border: none; border-top: 1px solid #e5e7eb; margin: 0; }
  .section-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #6b7280; }
  .field-group   { display: flex; flex-direction: column; gap: 6px; }
  .hint          { font-size: 11px; color: #9ca3af; }
  textarea       { font: 12px/1.5 ui-monospace, SFMono-Regular, Menlo, monospace; padding: 8px; border: 1px solid #d1d5db;
                   border-radius: 6px; resize: vertical; tab-size: 2; color: #111827; background: #fafafa; }
  textarea:focus { outline: 2px solid #6366f1; outline-offset: -1px; }
  .status        { font-size: 11px; color: #059669; }
  .status.bad    { color: #b91c1c; }
  .problems      { margin: 0; padding: 6px 8px 6px 22px; font-size: 12px; color: #991b1b; background: #fef2f2; border-radius: 6px; }
  .ref-btn       { align-self: flex-start; background: none; border: none; padding: 0; font-size: 12px; color: #6366f1; cursor: pointer; }
  .ref           { max-height: 220px; overflow: auto; font-size: 11px; color: #4b5563; display: flex; flex-direction: column; gap: 4px; }
  code           { font-size: 11px; color: #111827; background: #f3f4f6; padding: 0 3px; border-radius: 3px; }
</style>
