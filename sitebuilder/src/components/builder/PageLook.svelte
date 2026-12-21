<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Where the page's look comes from, with a way there: the site's theme for a page
  in a site, otherwise the page's own settings. Opens in a new tab, so unsaved
  edits to the page are kept.
-->
<script lang="ts">
  import type { SiteRecord } from '../../lib/sites/types.js';
  import { themeOf } from '../../lib/sites/siteTheme.js';
  import { library } from '../../lib/controller/themeController.js';

  export let site: SiteRecord | undefined;

  $: theme = site ? themeOf(site.config, $library) : undefined;
</script>

<div class="look">
  {#if site}
    <span>Look: <strong>{theme ? `${theme.name} theme` : 'custom colours and fonts'}</strong>, from {site.config.name}</span>
    <a href="/sites?site={site.id}#look" target="_blank" rel="noopener">Change the look for every page ↗</a>
  {:else}
    <span>Look: set on this page, under Colours and Themes.</span>
  {/if}
</div>

<style>
  .look { display: flex; flex-direction: column; gap: 4px; padding: 8px 10px; border-radius: 6px; background: #f3f4f6; color: #374151; font-size: 12px; }
  a     { color: #4f46e5; }
</style>
