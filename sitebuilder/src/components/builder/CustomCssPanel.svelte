<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Page custom CSS / SCSS editor (docs/style.md §4). Compiled by ISP, scoped to
  this page and layered above theme and site CSS.
-->
<script lang="ts">
  import { config } from '../../lib/stores/builderStore.js';
  import { editCustomCss, cssStatus, cssProblems } from '../../lib/controller/customCssController.js';
  import { PUBLIC_CLASSES, PUBLIC_VARIABLES } from '../../lib/styles/stylingApi.js';
  import OptionButtons from './OptionButtons.svelte';
  import { editingTemplate } from '../../lib/controller/templateEditController.js';

  const LANGS: { value: 'css' | 'scss'; label: string }[] = [{ value: 'css', label: 'CSS' }, { value: 'scss', label: 'SCSS' }];
  const PLACEHOLDER = `.isp-card__title {\n  font-weight: 700;\n}\n:root {\n  --accent: #2f6b3a;\n}`;

  $: css = $config.custom_css ?? { lang: 'css', source: '', compiled: '', hash: '' };
  $: status = { idle: '', compiling: 'Checking…', ok: 'Applied to the preview', error: 'Not applied' }[$cssStatus];
  let showRef = false;
</script>

<div class="divider"></div>
<span class="section-label">Custom CSS</span>

<div class="field-group">
  <OptionButtons options={LANGS} value={css.lang} on:change={e => editCustomCss({ lang: e.detail === 'scss' ? 'scss' : 'css' })} />
  <textarea class="isp-css-editor" spellcheck="false" rows="10" placeholder={PLACEHOLDER}
            aria-label="Custom CSS" value={css.source}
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
    {$editingTemplate ? 'Pages made from this template start with these rules.' : 'Rules apply to this page only'} and win over theme styles. Images and fonts must be
    uploaded to ISP; external URLs and @import aren't allowed.
  </span>
  <button class="ref-btn" on:click={() => (showRef = !showRef)}>
    {showRef ? 'Hide' : 'Show'} classes and variables
  </button>
  {#if showRef}
    <div class="ref">
      {#each PUBLIC_VARIABLES as v}<div><code>{v.name}</code> {v.description}</div>{/each}
      {#each PUBLIC_CLASSES as c}<div><code>.{c.name}</code> {c.description}</div>{/each}
    </div>
  {/if}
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
