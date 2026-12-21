<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Page-level type and detail settings (docs/style.md §3): heading/body fonts,
  card layout, badge position, stock colours, eyebrow case, chip style and the
  top filter bar's background.
-->
<script lang="ts">
  import { config, patchTheme } from '../../lib/stores/builderStore.js';
  import { defaultTheme, type FontKey, type ThemeConfig } from '../../lib/types.js';
  import { FONTS } from '../../lib/helpers/themeHelper.js';
  import OptionButtons from './OptionButtons.svelte';
  import ColorField from './ColorField.svelte';

  type Opt<K extends keyof ThemeConfig> = { value: ThemeConfig[K]; label: string }[];
  const FONT_OPTS = Object.entries(FONTS).map(([value, f]) => ({ value: value as FontKey, label: f.label }));
  const CARD: Opt<'card_layout'>     = [{ value: 'standard', label: 'Image + details' }, { value: 'image-only', label: 'Image only' }];
  const BADGE: Opt<'badge_position'> = [{ value: 'top-left', label: 'Top left' }, { value: 'top-right', label: 'Top right' }, { value: 'bottom-left', label: 'Bottom left' }];
  const EYEBROW: Opt<'eyebrow_case'> = [{ value: 'upper', label: 'UPPER' }, { value: 'none', label: 'As typed' }];
  const CHIPS: Opt<'chip_style'>     = [{ value: 'outline', label: 'Outline' }, { value: 'soft', label: 'Soft' }, { value: 'filled', label: 'Filled' }];
  const STOCK: { key: 'in_stock' | 'low_stock' | 'sold_out'; label: string }[] = [
    { key: 'in_stock', label: 'In stock' }, { key: 'low_stock', label: 'Low stock' }, { key: 'sold_out', label: 'Sold out' },
  ];

  $: t = { ...defaultTheme(), ...$config.theme };
  const fontValue = (e: Event) => (e.currentTarget as HTMLSelectElement).value as FontKey | '';
</script>

<div class="divider"></div>
<span class="section-label">Type & details</span>

<div class="sub-field">
  <span>Headings</span>
  <select aria-label="Heading font" value={t.font_heading} on:change={e => patchTheme({ font_heading: fontValue(e) })}>
    <option value="">Same as page font</option>
    {#each FONT_OPTS as o}<option value={o.value}>{o.label}</option>{/each}
  </select>
</div>
<div class="sub-field">
  <span>Body text</span>
  <select aria-label="Body font" value={t.font_body} on:change={e => patchTheme({ font_body: fontValue(e) })}>
    <option value="">Same as page font</option>
    {#each FONT_OPTS as o}<option value={o.value}>{o.label}</option>{/each}
  </select>
</div>

<div class="field-group">
  <span class="group-label">Result cards</span>
  <OptionButtons options={CARD} value={t.card_layout} on:change={e => patchTheme({ card_layout: e.detail })} />
</div>
<div class="field-group">
  <span class="group-label">Badge position</span>
  <OptionButtons options={BADGE} value={t.badge_position} on:change={e => patchTheme({ badge_position: e.detail })} />
</div>
<div class="field-group">
  <span class="group-label">Hero eyebrow</span>
  <OptionButtons options={EYEBROW} value={t.eyebrow_case} on:change={e => patchTheme({ eyebrow_case: e.detail })} />
</div>
<div class="field-group">
  <span class="group-label">Search chips</span>
  <OptionButtons options={CHIPS} value={t.chip_style} on:change={e => patchTheme({ chip_style: e.detail })} />
</div>
{#each STOCK as { key, label }}
  <ColorField {label} value={t[key]} on:change={e => patchTheme({ [key]: e.detail })} />
{/each}
<ColorField label="Filter bar" value={t.filter_bar_bg || t.surface} on:change={e => patchTheme({ filter_bar_bg: e.detail })} />

<style>
  .divider       { border: none; border-top: 1px solid #e5e7eb; margin: 0; }
  .section-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #6b7280; }
  .field-group   { display: flex; flex-direction: column; gap: 6px; }
  .group-label   { font-size: 12px; font-weight: 600; color: #374151; }
  .sub-field     { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; color: #374151; }
  .sub-field select { max-width: 60%; padding: 5px 8px; border: 1px solid #d1d5db; border-radius: 6px; font-size: 12px; }
</style>
