<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  Panel top while editing a template: its name, description and page kind.
-->
<script lang="ts">
  import { config, patchConfig } from '../../lib/stores/builderStore.js';
  import { templateDescription, templateSaveState } from '../../lib/controller/templateEditController.js';
</script>

<p class="note">You're editing a template: its sections, colours, fonts, theme and CSS/SCSS
  (further down). Pages already made from it keep their own copy. On pages in a site,
  the site's theme still sets the colours and fonts.</p>
<label>Template name
  <input type="text" maxlength="80" value={$config.page_title} on:input={e => patchConfig({ page_title: e.currentTarget.value })} />
</label>
<label>Description
  <input type="text" maxlength="300" bind:value={$templateDescription} placeholder="What pages it's for" />
</label>
<p class="kind">For {($config.kind ?? 'search') === 'search' ? 'search pages' : 'content pages'}</p>
{#if $templateSaveState.problems.length}
  <ul class="errors" role="alert">{#each $templateSaveState.problems as p}<li>{p}</li>{/each}</ul>
{/if}

<style>
  .note   { margin: 0; padding: 8px 10px; border-radius: 6px; background: #eef2ff; color: #3730a3; font-size: 12px; }
  label   { display: flex; flex-direction: column; gap: 4px; font-size: 12px; font-weight: 600; color: #374151; }
  input   { padding: 6px 8px; border: 1px solid #d1d5db; border-radius: 6px; font: inherit; font-weight: 400; }
  .kind   { margin: 0; font-size: 12px; color: #6b7280; }
  .errors { margin: 0; padding: 6px 8px 6px 22px; font-size: 12px; color: #991b1b; background: #fef2f2; border-radius: 6px; }
</style>
