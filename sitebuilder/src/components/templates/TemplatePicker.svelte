<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  Choose the template a new page starts from: yours, built-in, or a blank search page.
-->
<script lang="ts">
  import type { TemplateChoice } from '../../lib/templates/templateChoices.js';

  export let choices: TemplateChoice[];
  export let value = '';
  export let name = 'template';
  /** An extra first option, e.g. "No page yet". */
  export let none: { ref: string; label: string } | null = null;
</script>

<div class="picker" role="radiogroup">
  {#if none}
    <label class="opt" class:on={value === none.ref}>
      <input type="radio" {name} value={none.ref} bind:group={value} />
      <span><strong>{none.label}</strong></span>
    </label>
  {/if}
  {#each choices as c (c.ref)}
    <label class="opt" class:on={value === c.ref}>
      <input type="radio" {name} value={c.ref} bind:group={value} />
      <span>
        <strong>{c.name}</strong>
        <em>{c.builtin ? (c.ref ? 'Built in' : '') : 'Yours'}{c.ref ? ' · ' : ''}{c.kind === 'search' ? 'Search page' : 'Content page'}</em>
        {#if c.description}<small>{c.description}</small>{/if}
      </span>
    </label>
  {/each}
</div>

<style>
  .picker { display: flex; flex-direction: column; gap: 6px; max-height: 320px; overflow: auto; }
  .opt    { display: flex; gap: 10px; align-items: flex-start; padding: 8px 10px; border: 1px solid #e5e7eb; border-radius: 8px;
            background: #fff; cursor: pointer; font-weight: 400; }
  .opt.on { border-color: #6366f1; background: #eef2ff; }
  .opt span { display: flex; flex-direction: column; gap: 2px; font-size: 13px; color: #111827; }
  em      { font-style: normal; font-size: 11px; color: #6366f1; }
  small   { font-size: 12px; color: #6b7280; }
  input   { margin-top: 3px; }
</style>
