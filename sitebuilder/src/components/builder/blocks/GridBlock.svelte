<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import type { ThemeConfig } from '../../../lib/types.js';
  import { defaultTheme } from '../../../lib/types.js';
  import { themeStyle } from '../../../lib/helpers/themeHelper.js';

  export let columns:      number = 3;
  export let accent_color: string;
  export let theme:        ThemeConfig = defaultTheme();
  /** Pipeline pages: source tab labels shown above the grid. */
  export let tabs:         string[] = [];

  $: style = `${themeStyle(theme, accent_color)};--cols:${columns}`;
</script>

<!-- Mock grid using the same theme variables as the published card. -->
<div class="block-preview grid-preview" {style}>
  {#if tabs.length}
    <div class="mock-tabs" aria-label="Result tabs (preview)">
      {#each tabs as t, i}<span class="mock-tab" class:on={i === 0}>{t}</span>{/each}
    </div>
  {/if}
  <div class="mock-grid">
    {#each Array(columns * 2) as _, i}
      <div class="mock-card" class:hover={theme.hover_effect && i === 0}>
        <div class="mock-img"></div>
        <div class="mock-body">
          <div class="mock-sub"></div>
          {#each Array(theme.title_lines) as _, l}
            <div class="mock-title" style={l === theme.title_lines - 1 && theme.title_lines > 1 ? 'width:55%' : ''}></div>
          {/each}
          <div class="mock-price"></div>
        </div>
      </div>
    {/each}
  </div>
</div>

<style>
  .mock-tabs { display: flex; gap: 2px; margin-bottom: 12px; border-bottom: 1px solid var(--border); overflow: hidden; }
  .mock-tab  { padding: 6px 12px; font-size: 12px; color: var(--text-muted); border-bottom: 2px solid transparent; margin-bottom: -1px; white-space: nowrap; }
  .mock-tab.on { color: var(--accent); border-bottom-color: var(--accent); font-weight: 600; }
  .grid-preview { padding: 16px 20px; background: var(--bg); border-radius: 6px; font-family: var(--font); }
  .mock-grid    { display: grid; grid-template-columns: repeat(var(--cols), 1fr); gap: calc(var(--gap) * 0.6); }
  .mock-card    { background: var(--surface); border: 1px solid var(--card-border); box-shadow: var(--card-shadow);
                  border-radius: calc(var(--radius-card) * 0.7); overflow: hidden; text-align: var(--card-align); }
  .mock-card.hover { transform: translateY(var(--card-lift)); box-shadow: var(--card-shadow-hover); }
  .mock-img     { aspect-ratio: var(--img-ratio); background: var(--surface-sunken); }
  .mock-body    { display: flex; flex-direction: column; align-items: var(--card-justify); padding: 8px 10px 10px; gap: 5px; }
  .mock-sub     { height: 6px; width: 35%; background: var(--border); border-radius: 3px; }
  .mock-title   { height: 8px; width: 85%; background: var(--text); opacity: 0.25; border-radius: 3px; }
  .mock-price   { height: 9px; width: 30%; background: var(--price-color); opacity: 0.7; border-radius: 3px; margin-top: 3px; }
</style>
