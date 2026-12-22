<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import {
    config, selectedId, selectedBlock,
    indexFields, facetFields, pipelineTabs, editingTab, tabFacetOptions,
    patchConfig, patchCard, patchGrid, patchChat, patchFeatures, patchTheme, toggleFacet,
    toggleTabFacet, patchTabChat,
  } from '../../lib/stores/builderStore.js';
  import { editTab } from '../../lib/controller/pageController.js';
  import { defaultTheme, type SearchMode, type ThemeConfig } from '../../lib/types.js';
  import { FONTS, PAGE_WIDTHS, SCHEMES, safeImage, type ColorScheme } from '../../lib/helpers/themeHelper.js';
  import { logoToDataUrl } from '../../lib/helpers/logoUpload.js';
  import OptionButtons from './OptionButtons.svelte';
  import { facetsFor, isPipelinePage, isSourceTab, tabChat } from '../../lib/search/pageSource.js';
  import ColorField from './ColorField.svelte';
  import CustomCssPanel from './CustomCssPanel.svelte';
  import ThemeDetailsPanel from './ThemeDetailsPanel.svelte';
  import SectionsPanel from './sections/SectionsPanel.svelte';
  import ThemesPanel from './ThemesPanel.svelte';
  import TemplateSettings from './TemplateSettings.svelte';
  import { editingTemplate } from '../../lib/controller/templateEditController.js';
  import { usesSections } from '../../lib/controller/builderViewController.js';
  import PageSitePanel from './PageSitePanel.svelte';
  import TemplatesPanel from './TemplatesPanel.svelte';

  type Opt<K extends keyof ThemeConfig> = { value: ThemeConfig[K]; label: string }[];
  const WIDTHS = Object.entries(PAGE_WIDTHS).map(([value, w]) => ({ value, label: w.label })) as Opt<'page_width'>;
  const FONT_OPTS = Object.entries(FONTS).map(([value, f]) => ({ value, label: f.label })) as Opt<'font'>;
  const SIDE: Opt<'side_padding'>   = [{ value: 'none', label: 'None' }, { value: 'small', label: 'Small' }, { value: 'normal', label: 'Normal' }];
  const DENSITY: Opt<'density'>     = [{ value: 'comfortable', label: 'Comfortable' }, { value: 'compact', label: 'Compact' }];
  const NAV: Opt<'nav_style'>       = [{ value: 'light', label: 'Light' }, { value: 'accent', label: 'Accent' }, { value: 'custom', label: 'Custom' }];
  const CARD: Opt<'card_style'>     = [{ value: 'bordered', label: 'Border' }, { value: 'shadow', label: 'Shadow' }, { value: 'flat', label: 'Flat' }];
  const RATIO: Opt<'image_ratio'>   = [{ value: 'square', label: 'Square' }, { value: 'portrait', label: 'Portrait' }, { value: 'landscape', label: 'Wide' }];
  const FIT: Opt<'image_fit'>       = [{ value: 'cover', label: 'Fill' }, { value: 'contain', label: 'Whole image' }];
  const TITLE_LINES: ThemeConfig['title_lines'][] = [1, 2, 3];
  const ALIGN: Opt<'text_align'>    = [{ value: 'left', label: 'Left' }, { value: 'center', label: 'Centre' }];
  const BUTTONS: Opt<'button_shape'>  = [{ value: 'pill', label: 'Pill' }, { value: 'rounded', label: 'Rounded' }, { value: 'square', label: 'Square' }];
  const PRICE: Opt<'price_color'>     = [{ value: 'text', label: 'Text' }, { value: 'accent', label: 'Accent' }, { value: 'custom', label: 'Custom' }];
  // Pipeline pages search several indexes: cards use each source's mapping
  // (set in ISP), and features that need a single index are off.
  $: pipelinePage = isPipelinePage($config);
  // The published page hides the price filter and price sorts when the index has no prices.
  $: noPriceField = $indexFields.length > 0 && !!$config.card.price_field
    && !$indexFields.some(f => f.name === $config.card.price_field);
  // Pipeline pages set facets and chat per tab: the All tab uses the page's
  // facets (fields every source shares); a source tab picks from its index's facets.
  $: tabKey = pipelinePage ? $editingTab : '';
  $: sourceTab = pipelinePage && isSourceTab(tabKey);
  $: tabLabel = $pipelineTabs.find(t => t.key === tabKey)?.label ?? tabKey;
  $: facetOptions = sourceTab ? ($tabFacetOptions[tabKey] ?? []) : $facetFields;
  $: chosenFacets = sourceTab ? facetsFor($config, tabKey, facetOptions) : $config.facets;
  $: chat = sourceTab ? tabChat($config, tabKey) : $config.chat;
  $: chatPatch = (patch: Partial<typeof chat>) => (sourceTab ? patchTabChat(tabKey, patch) : patchChat(patch));
  $: if (sourceTab && !$tabFacetOptions[tabKey]) editTab(tabKey);   // e.g. a saved page reopened on a source tab

  const BADGE: Opt<'badge_style'>     = [{ value: 'light', label: 'Light' }, { value: 'accent', label: 'Accent' }, { value: 'dark', label: 'Dark' }, { value: 'custom', label: 'Custom' }];
  const FOOTER: Opt<'footer_style'>   = [{ value: 'light', label: 'Light' }, { value: 'dark', label: 'Dark' }, { value: 'accent', label: 'Accent' }, { value: 'custom', label: 'Custom' }];
  const ANNOUNCE: Opt<'announcement_style'> = [{ value: 'accent', label: 'Accent' }, { value: 'dark', label: 'Dark' }, { value: 'light', label: 'Light' }, { value: 'custom', label: 'Custom' }];
  const HERO: Opt<'hero_style'>       = [{ value: 'gradient', label: 'Gradient' }, { value: 'plain', label: 'Plain' }, { value: 'accent', label: 'Accent' }, { value: 'custom', label: 'Colour' }, { value: 'image', label: 'Image' }];

  function applyScheme(sc: ColorScheme) {
    patchConfig({ accent_color: sc.accent });
    patchTheme({ background: sc.background, surface: sc.surface, text_color: sc.text_color });
  }
  $: activeScheme = SCHEMES.find(sc =>
    sc.accent.toLowerCase() === $config.accent_color.toLowerCase() &&
    sc.background === theme.background && sc.surface === theme.surface && sc.text_color === theme.text_color)?.label;

  let logoError = '';
  let logoBusy  = false;
  let logoInput: HTMLInputElement;
  async function onLogoFile(file: File | undefined) {
    if (!file) return;
    logoError = ''; logoBusy = true;
    try { patchTheme({ logo_image: await logoToDataUrl(file) }); }
    catch (e: any) { logoError = e?.message ?? 'Could not use that image.'; }
    finally { logoBusy = false; if (logoInput) logoInput.value = ''; }
  }
  function onLogoUrl(v: string) {
    const t = v.trim();
    logoError = t && !safeImage(t) ? 'Use an https:// image URL.' : '';
    if (!t || safeImage(t)) patchTheme({ logo_image: t });
  }
  let heroError = '';
  function onHeroUrl(v: string) {
    const t = v.trim();
    heroError = t && !/^https?:\/\/\S+$/.test(t) ? 'Use an https:// image URL.' : '';
    if (!heroError) patchTheme({ hero_image: t });
  }
  function setFont(v: string) { if (v in FONTS) patchTheme({ font: v as ThemeConfig['font'] }); }
  $: logoIsUpload = theme.logo_image.startsWith('data:');

  const COLORS: { key: 'background' | 'surface' | 'text_color'; label: string }[] = [
    { key: 'background', label: 'Background' }, { key: 'surface', label: 'Cards & panels' }, { key: 'text_color', label: 'Text' },
  ];

  $: theme = $config.theme;

  const MODES: { value: SearchMode; label: string }[] = [
    { value: 'hybrid',   label: 'Hybrid' },
    { value: 'semantic', label: 'Semantic' },
    { value: 'lexical',  label: 'Keyword' },
  ];

  $: block = $selectedBlock;
  $: type  = block?.type ?? null;
</script>

<aside class="props-panel">
  <div class="props-header">
    {#if type === 'nav'}    Nav
    {:else if type === 'search'} Search Bar
    {:else if type === 'grid'}   Product Grid
    {:else if type === 'footer'} Footer
    {:else if $editingTemplate}  Template Settings
    {:else}                      Page Settings
    {/if}
  </div>

  <div class="props-body">

    <!-------------------------------- PAGE GLOBAL -------------------------------->
    {#if !type}
      {#if $editingTemplate}
        <TemplateSettings />
        <SectionsPanel />
      {:else}
      <div class="field-group">
        <label>Page title</label>
        <input type="text" value={$config.page_title}
               on:input={e => patchConfig({ page_title: e.currentTarget.value })} />
      </div>
      <div class="field-group">
        <label>Slug <span class="hint">(URL: /p/your-slug)</span></label>
        <input type="text" value={$config.slug}
               on:input={e => patchConfig({ slug: e.currentTarget.value })} />
      </div>

      {#if $usesSections}<PageSitePanel /><SectionsPanel />{/if}
      {/if}

      <div class="divider"></div>
      <span class="section-label">Colours</span>

      <div class="scheme-grid">
        {#each SCHEMES as sc}
          <button class="scheme" class:scheme-on={activeScheme === sc.label} title={sc.label}
                  on:click={() => applyScheme(sc)}>
            <span class="scheme-swatch" style="background:{sc.background}">
              <span style="background:{sc.surface}; border-color:color-mix(in srgb, {sc.text_color} 15%, {sc.surface})">
                <i style="background:{sc.accent}"></i><i style="background:{sc.text_color}"></i>
              </span>
            </span>
            <span class="scheme-name">{sc.label}</span>
          </button>
        {/each}
      </div>

      <ColorField label="Accent" value={$config.accent_color} on:change={e => patchConfig({ accent_color: e.detail })} />
      {#each COLORS as { key, label }}
        <ColorField {label} value={theme[key]} on:change={e => patchTheme({ [key]: e.detail })} />
      {/each}
      <span class="hint">Pick a colour or type a hex code like #e11d48.</span>

      <div class="divider"></div>
      <span class="section-label">Layout & type</span>

      <div class="field-group">
        <span class="group-label">Content width</span>
        <OptionButtons options={WIDTHS} value={theme.page_width} on:change={e => patchTheme({ page_width: e.detail })} />
      </div>
      <div class="field-group">
        <span class="group-label">Side spacing</span>
        <OptionButtons options={SIDE} value={theme.side_padding} on:change={e => patchTheme({ side_padding: e.detail })} />
        <span class="hint">Use Full width + None for edge-to-edge results.</span>
      </div>
      <div class="field-group">
        <span class="group-label">Spacing</span>
        <OptionButtons options={DENSITY} value={theme.density} on:change={e => patchTheme({ density: e.detail })} />
      </div>
      <div class="sub-field">
        <span>Font</span>
        <select value={theme.font} on:change={e => setFont(e.currentTarget.value)}>
          {#each FONT_OPTS as o}<option value={o.value}>{o.label}</option>{/each}
        </select>
      </div>
      <div class="field-group">
        <span class="group-label">Buttons & search bar</span>
        <OptionButtons options={BUTTONS} value={theme.button_shape} on:change={e => patchTheme({ button_shape: e.detail })} />
      </div>

      <span class="hint">Logo, hero, card and footer styles are in each section's settings — click it on the canvas.</span>
      <button class="reset-btn" on:click={() => patchTheme(defaultTheme())}>Reset all style settings</button>
      {#if !$editingTemplate}
        {#if !$usesSections}<PageSitePanel />{/if}
        <TemplatesPanel />
      {/if}
      <ThemesPanel />
      {#if !$usesSections && !$editingTemplate}<SectionsPanel />{/if}
      <ThemeDetailsPanel />
      <CustomCssPanel />
    {/if}

    <!-------------------------------- NAV -------------------------------->
    {#if type === 'nav'}
      <div class="field-group">
        <span class="group-label">Show in header</span>
        <label class="check-row" class:check-off={!safeImage(theme.logo_image)}>
          <input type="checkbox" checked={theme.show_logo} disabled={!safeImage(theme.logo_image)}
                 on:change={e => patchTheme({ show_logo: e.currentTarget.checked })} />
          Logo {#if !safeImage(theme.logo_image)}<span class="hint">— upload one below</span>{/if}
        </label>
        <label class="check-row">
          <input type="checkbox" checked={theme.show_logo_text}
                 on:change={e => patchTheme({ show_logo_text: e.currentTarget.checked })} />
          Store name
        </label>
        <label class="check-row">
          <input type="checkbox" checked={theme.nav_search}
                 on:change={e => patchTheme({ nav_search: e.currentTarget.checked })} />
          Search bar
        </label>
        <span class="hint">Or hover an item in the header preview and click its eye. The eye at the far right hides the whole header.</span>
        {#if !theme.nav_search && !$config.blocks.find(b => b.type === 'search')?.visible}
          <span class="err">The main search bar is hidden too — shoppers will have no way to search.</span>
        {/if}
        {#if !theme.show_logo_text && !(theme.show_logo && safeImage(theme.logo_image))}
          <span class="err">Neither logo nor store name is shown — the header has no branding.</span>
        {/if}
      </div>

      <div class="divider"></div>

      <div class="field-group">
        <label>Store name</label>
        <input type="text" value={$config.logo_text} placeholder={$config.page_title}
               on:input={e => patchConfig({ logo_text: e.currentTarget.value })} />
      </div>

      <div class="field-group">
        <span class="group-label">Logo image</span>
        {#if safeImage(theme.logo_image)}
          <div class="logo-preview"
               style={theme.nav_style === 'accent' ? `background:${$config.accent_color}` : theme.nav_style === 'custom' ? `background:${theme.nav_bg}` : ''}>
            <img src={safeImage(theme.logo_image)} alt="Logo preview" style="height:{Math.min(theme.logo_height, 48)}px" />
            <button class="logo-remove" on:click={() => { patchTheme({ logo_image: '' }); logoError = ''; }}
                    aria-label="Remove logo">✕</button>
          </div>
        {/if}
        <div class="logo-actions">
          <button class="upload-btn" on:click={() => logoInput.click()} disabled={logoBusy}>
            {logoBusy ? 'Processing…' : safeImage(theme.logo_image) ? 'Replace…' : 'Upload…'}
          </button>
          <input bind:this={logoInput} type="file" accept="image/png,image/jpeg,image/webp,image/gif,image/svg+xml" hidden
                 on:change={e => onLogoFile(e.currentTarget.files?.[0])} />
        </div>
        <input type="text" placeholder="…or paste an https:// image URL"
               value={logoIsUpload ? '' : theme.logo_image} on:change={e => onLogoUrl(e.currentTarget.value)} />
        {#if logoError}<span class="err">{logoError}</span>{/if}
        <span class="hint">PNG with transparency or SVG works best. Also used as the browser-tab icon.</span>
      </div>

      {#if safeImage(theme.logo_image)}
        <div class="field-group">
          <div class="sub-field">
            <span>Logo height</span>
            <span class="color-val">{theme.logo_height}px</span>
          </div>
          <input type="range" min="16" max="72" step="2" value={theme.logo_height}
                 on:input={e => patchTheme({ logo_height: Number(e.currentTarget.value) })} />
        </div>
      {/if}

      <div class="field-group">
        <span class="group-label">Bar colour</span>
        <OptionButtons options={NAV} value={theme.nav_style} on:change={e => patchTheme({ nav_style: e.detail })} />
        {#if theme.nav_style === 'custom'}
          <ColorField label="Background" value={theme.nav_bg} on:change={e => patchTheme({ nav_bg: e.detail })} />
          <ColorField label="Text & logo" value={theme.nav_fg} on:change={e => patchTheme({ nav_fg: e.detail })} />
        {/if}
        <ColorField label="Accent" value={$config.accent_color} on:change={e => patchConfig({ accent_color: e.detail })} />
        <span class="hint">The accent colour is shared — it also colours buttons, links and highlights.</span>
      </div>

      <div class="divider"></div>

      <div class="field-group">
        <span class="group-label">Announcement bar</span>
        <input type="text" maxlength="200" placeholder="e.g. Free shipping on orders over $50"
               value={theme.announcement} on:input={e => patchTheme({ announcement: e.currentTarget.value })} />
        {#if theme.announcement.trim()}
          <OptionButtons options={ANNOUNCE} value={theme.announcement_style} on:change={e => patchTheme({ announcement_style: e.detail })} />
          {#if theme.announcement_style === 'custom'}
            <ColorField label="Background" value={theme.announce_bg} on:change={e => patchTheme({ announce_bg: e.detail })} />
            <ColorField label="Text" value={theme.announce_fg} on:change={e => patchTheme({ announce_fg: e.detail })} />
          {/if}
        {:else}
          <span class="hint">Leave empty to hide the bar.</span>
        {/if}
      </div>
    {/if}

    <!-------------------------------- SEARCH -------------------------------->
    {#if type === 'search'}
      <div class="field-group">
        <span class="group-label">Headline</span>
        <input type="text" maxlength="120" placeholder="e.g. Find something you’ll love"
               value={theme.hero_title} on:input={e => patchTheme({ hero_title: e.currentTarget.value })} />
        <input type="text" maxlength="240" placeholder="Subtitle (optional)"
               value={theme.hero_subtitle} on:input={e => patchTheme({ hero_subtitle: e.currentTarget.value })} />
      </div>
      <div class="field-group">
        <span class="group-label">Background</span>
        <OptionButtons options={HERO} value={theme.hero_style} on:change={e => patchTheme({ hero_style: e.detail })} />
        {#if theme.hero_style === 'custom'}
          <ColorField label="Background" value={theme.hero_bg} on:change={e => patchTheme({ hero_bg: e.detail })} />
          <ColorField label="Text" value={theme.hero_fg} on:change={e => patchTheme({ hero_fg: e.detail })} />
        {/if}
        {#if theme.hero_style === 'image'}
          <input type="text" placeholder="https:// image URL" value={theme.hero_image}
                 on:change={e => onHeroUrl(e.currentTarget.value)} />
          {#if heroError}<span class="err">{heroError}</span>
          {:else if !theme.hero_image}<span class="hint">Add an image URL — until then the gradient is shown.</span>{/if}
        {/if}
      </div>

      <div class="divider"></div>

      <div class="field-group">
        <span class="group-label">Search mode</span>
        <div class="cols-btns">
          {#each MODES as m}
            <button class="mode-btn" class:col-active={$config.features.search_mode === m.value}
                    on:click={() => patchFeatures({ search_mode: m.value })}>{m.label}</button>
          {/each}
        </div>
        <span class="hint">Hybrid blends keyword and meaning-based ranking.</span>
        <label class="check-row">
          <input type="checkbox" checked={$config.features.show_mode_toggle}
                 on:change={e => patchFeatures({ show_mode_toggle: e.currentTarget.checked })} />
          Let shoppers switch mode
        </label>
      </div>

      <div class="divider"></div>

      <div class="field-group">
        {#if pipelinePage}
          <span class="hint">Photo search isn't available on pipeline pages — it searches a single index.</span>
        {:else}
          <label class="check-row">
            <input type="checkbox" checked={$config.features.image_search}
                   on:change={e => patchFeatures({ image_search: e.currentTarget.checked })} />
            Photo search
          </label>
          <span class="hint">The camera button only appears if image search is enabled for this index in ISP.</span>
        {/if}
      </div>
    {/if}

    <!-------------------------------- GRID -------------------------------->
    {#if type === 'grid'}
      <div class="field-group">
        <span class="group-label">Search features</span>
        <label class="check-row">
          <input type="checkbox" checked={$config.features.ai_overview}
                 on:change={e => patchFeatures({ ai_overview: e.currentTarget.checked })} />
          AI overview above results
        </label>
        {#if pipelinePage}<span class="hint">Shown on a source's tab; the All tab mixes indexes, so it has none.</span>{/if}
        <label class="check-row">
          <input type="checkbox" checked={$config.features.sort}
                 on:change={e => patchFeatures({ sort: e.currentTarget.checked })} />
          Sort dropdown
        </label>
        {#if !pipelinePage}
          <label class="check-row">
            <input type="checkbox" checked={$config.features.price_filter}
                   on:change={e => patchFeatures({ price_filter: e.currentTarget.checked })} />
            Price-range filter
          </label>
          {#if noPriceField && $config.features.price_filter}
            <span class="hint">This index has no "{$config.card.price_field}" field, so the published page hides the price filter and price sorts.</span>
          {/if}
        {/if}
        <label class="check-row">
          <input type="checkbox" checked={$config.features.quick_view}
                 on:change={e => patchFeatures({ quick_view: e.currentTarget.checked })} />
          Quick view on card click
        </label>
      </div>

      <div class="divider"></div>

      <div class="field-group">
        <span class="group-label">Card style</span>
        <div class="cols-btns">
          {#each CARD as o}
            <button class="mode-btn" class:col-active={theme.card_style === o.value}
                    on:click={() => patchTheme({ card_style: o.value })}>{o.label}</button>
          {/each}
        </div>
      </div>

      <div class="field-group">
        <div class="sub-field">
          <span>Corner radius</span>
          <span class="color-val">{theme.card_radius}px</span>
        </div>
        <input type="range" min="0" max="24" step="2" value={theme.card_radius}
               on:input={e => patchTheme({ card_radius: Number(e.currentTarget.value) })} />
      </div>

      <div class="field-group">
        <span class="group-label">Image shape</span>
        <div class="cols-btns">
          {#each RATIO as o}
            <button class="mode-btn" class:col-active={theme.image_ratio === o.value}
                    on:click={() => patchTheme({ image_ratio: o.value })}>{o.label}</button>
          {/each}
        </div>
        <div class="cols-btns">
          {#each FIT as o}
            <button class="mode-btn" class:col-active={theme.image_fit === o.value}
                    on:click={() => patchTheme({ image_fit: o.value })}>{o.label}</button>
          {/each}
        </div>
        <span class="hint">“Whole image” suits cut-out product shots on white.</span>
      </div>

      <div class="field-group">
        <div class="sub-field">
          <span>Title lines</span>
          <div class="cols-btns">
            {#each TITLE_LINES as n}
              <button class="col-btn" class:col-active={theme.title_lines === n}
                      on:click={() => patchTheme({ title_lines: n })}>{n}</button>
            {/each}
          </div>
        </div>
        <div class="sub-field">
          <span>Text align</span>
          <div class="cols-btns">
            {#each ALIGN as o}
              <button class="mode-btn" class:col-active={theme.text_align === o.value}
                      on:click={() => patchTheme({ text_align: o.value })}>{o.label}</button>
            {/each}
          </div>
        </div>
        <label class="check-row">
          <input type="checkbox" checked={theme.hover_effect}
                 on:change={e => patchTheme({ hover_effect: e.currentTarget.checked })} />
          Lift and zoom on hover
        </label>
      </div>

      <div class="field-group">
        <span class="group-label">Price colour</span>
        <OptionButtons options={PRICE} value={theme.price_color} on:change={e => patchTheme({ price_color: e.detail })} />
        {#if theme.price_color === 'custom'}
          <ColorField label="Price" value={theme.price_hex} on:change={e => patchTheme({ price_hex: e.detail })} />
        {/if}
      </div>
      {#if $config.card.badge_field}
        <div class="field-group">
          <span class="group-label">Badge</span>
          <OptionButtons options={BADGE} value={theme.badge_style} on:change={e => patchTheme({ badge_style: e.detail })} />
          {#if theme.badge_style === 'custom'}
            <ColorField label="Background" value={theme.badge_bg} on:change={e => patchTheme({ badge_bg: e.detail })} />
            <ColorField label="Text" value={theme.badge_fg} on:change={e => patchTheme({ badge_fg: e.detail })} />
          {/if}
        </div>
      {/if}

      <div class="divider"></div>

      <div class="field-group">
        <label>Columns</label>
        <div class="cols-row">
          {#each ['Desktop', 'Tablet', 'Mobile'] as label, i}
            {@const key = label.toLowerCase()}
            {@const opts = i === 0 ? [2,3,4,5] : i === 1 ? [1,2,3] : [1,2]}
            <div class="cols-group">
              <span class="cols-label">{label}</span>
              <div class="cols-btns">
                {#each opts as n}
                  <button
                    class="col-btn"
                    class:col-active={$config.grid[key] === n}
                    on:click={() => patchGrid({ [key]: n })}
                  >{n}</button>
                {/each}
              </div>
            </div>
          {/each}
        </div>
      </div>

      <div class="field-group">
        <label>Cards per page</label>
        <div class="cols-btns">
          {#each [6, 9, 12, 24] as n}
            <button
              class="col-btn"
              class:col-active={($config.grid.per_page ?? 12) === n}
              on:click={() => patchGrid({ per_page: n })}
            >{n}</button>
          {/each}
        </div>
      </div>

      <div class="divider"></div>

      <div class="field-group">
        <label>Card fields</label>
        {#if pipelinePage}
          <span class="hint">Each source's title, price, image, badge and link come from its field mapping in ISP (Pipelines → the source's tab).</span>
        {:else}
        <div class="sub-field">
          <span>URL</span>
          <select value={$config.card.url_field}
                  on:change={e => patchCard({ url_field: e.currentTarget.value })}>
            <option value="">— none —</option>
            {#each $indexFields as f}
              <option value={f.name}>{f.name}</option>
            {/each}
          </select>
        </div>
        <div class="sub-field">
          <span>Badge</span>
          <select value={$config.card.badge_field}
                  on:change={e => patchCard({ badge_field: e.currentTarget.value })}>
            <option value="">— none —</option>
            {#each $indexFields as f}
              <option value={f.name}>{f.name}</option>
            {/each}
          </select>
        </div>
        <div class="sub-field">
          <span>Subtitle</span>
          <select value={$config.card.subtitle_field}
                  on:change={e => patchCard({ subtitle_field: e.currentTarget.value })}>
            <option value="">— none —</option>
            {#each $indexFields as f}
              <option value={f.name}>{f.name}</option>
            {/each}
          </select>
        </div>
        {/if}
        <label class="check-row">
          <input type="checkbox" checked={$config.card.show_price}
                 on:change={e => patchCard({ show_price: e.currentTarget.checked })} />
          Show price
        </label>
        <label class="check-row">
          <input type="checkbox" checked={$config.card.show_in_stock}
                 on:change={e => patchCard({ show_in_stock: e.currentTarget.checked })} />
          Show in-stock badge
        </label>
      </div>

      {#if pipelinePage && $pipelineTabs.length}
        <div class="divider"></div>
        <div class="field-group">
          <label for="tab-pick">Configure tab</label>
          <span class="hint">Facets and chat are set per tab. You can also click a tab on the canvas.</span>
          <select id="tab-pick" value={tabKey} on:change={e => editTab(e.currentTarget.value)}>
            {#each $pipelineTabs as t}<option value={t.key}>{t.label}</option>{/each}
          </select>
        </div>
      {/if}

      {#if facetOptions.length > 0 || sourceTab}
        <div class="divider"></div>
        <div class="field-group">
          <label>Sidebar facets{#if pipelinePage} — {tabLabel}{/if}</label>
          {#if sourceTab}
            <span class="hint">Fields marked as facets on this index in ISP.</span>
            {#if !facetOptions.length}<span class="hint">This index has no facet fields.</span>{/if}
          {:else if pipelinePage}
            <span class="hint">Fields every source in the pipeline shares.</span>
          {/if}
          {#each facetOptions as f}
            <label class="check-row">
              <input type="checkbox" checked={chosenFacets.includes(f)}
                     on:change={() => (sourceTab ? toggleTabFacet(tabKey, f, facetOptions) : toggleFacet(f))} />
              {f}
            </label>
          {/each}
        </div>
      {/if}

      <div class="divider"></div>

      <div class="field-group">
        <label>Chat assistant{#if pipelinePage} — {tabLabel}{/if}</label>
        {#if pipelinePage && !sourceTab}
          <span class="hint">Chat answers from one index, so the All tab has none. Pick a source tab to set up its chat.</span>
        {:else}
          {#if sourceTab}<span class="hint">Answers from this tab's index. Switching tabs starts a new conversation.</span>{/if}
          <label class="check-row">
            <input type="checkbox" checked={chat.enabled}
                   on:change={e => chatPatch({ enabled: e.currentTarget.checked })} />
            Enable chat
          </label>
          {#if chat.enabled}
            <input class="mt-4" type="text" placeholder="Assistant title"
                   value={chat.title}
                   on:input={e => chatPatch({ title: e.currentTarget.value })} />
            <input type="text" placeholder="Placeholder text"
                   value={chat.placeholder}
                   on:input={e => chatPatch({ placeholder: e.currentTarget.value })} />
            <label class="check-row">
              <input type="checkbox" checked={chat.suggestions}
                     on:change={e => chatPatch({ suggestions: e.currentTarget.checked })} />
              Suggestions while typing
            </label>
          {/if}
        {/if}
      </div>
    {/if}

    <!-------------------------------- FOOTER -------------------------------->
    {#if type === 'footer'}
      <div class="field-group">
        <span class="group-label">Style</span>
        <OptionButtons options={FOOTER} value={theme.footer_style} on:change={e => patchTheme({ footer_style: e.detail })} />
        {#if theme.footer_style === 'custom'}
          <ColorField label="Background" value={theme.footer_bg} on:change={e => patchTheme({ footer_bg: e.detail })} />
          <ColorField label="Text" value={theme.footer_fg} on:change={e => patchTheme({ footer_fg: e.detail })} />
        {/if}
      </div>
      <div class="field-group">
        <label>Footer text</label>
        <input type="text" value={$config.footer_text}
               on:input={e => patchConfig({ footer_text: e.currentTarget.value })} />
      </div>
    {/if}

  </div>
</aside>

<style>
  .props-panel  { width: 260px; flex-shrink: 0; border-left: 1px solid #e5e7eb;
                  display: flex; flex-direction: column; background: #fafafa; }
  .props-header { padding: 14px 16px; font-size: 12px; font-weight: 700;
                  text-transform: uppercase; letter-spacing: 0.06em;
                  color: #6b7280; border-bottom: 1px solid #e5e7eb; }
  .props-body   { flex: 1; overflow-y: auto; padding: 16px; display: flex;
                  flex-direction: column; gap: 16px; }
  .field-group  { display: flex; flex-direction: column; gap: 6px; }
  label         { font-size: 12px; font-weight: 600; color: #374151; }
  .hint         { font-weight: 400; font-size: 11px; color: #9ca3af; }
  input[type="text"], select {
    padding: 7px 10px; border: 1px solid #d1d5db; border-radius: 6px;
    font-size: 12px; font-family: inherit; background: #fff; outline: none;
    color: #111;
  }
  input[type="text"]:focus, select:focus { border-color: #6366f1; }
  .color-row    { display: flex; align-items: center; gap: 8px; }
  input[type="color"] { width: 36px; height: 36px; border: none; border-radius: 6px;
                        cursor: pointer; padding: 2px; }
  .color-val    { font-size: 12px; color: #6b7280; font-family: monospace; }
  .cols-row     { display: flex; flex-direction: column; gap: 10px; }
  .cols-group   { display: flex; align-items: center; justify-content: space-between; }
  .cols-label   { font-size: 12px; color: #6b7280; }
  .cols-btns    { display: flex; gap: 4px; }
  .col-btn      { width: 30px; height: 26px; border: 1px solid #d1d5db; border-radius: 5px;
                  background: #fff; font-size: 12px; cursor: pointer; }

  .col-btn.col-active, .mode-btn.col-active { background: #6366f1; border-color: #6366f1; color: #fff; }
  .group-label  { font-size: 12px; font-weight: 600; color: #374151; }
  .mode-btn     { flex: 1; height: 26px; padding: 0 8px; border: 1px solid #d1d5db; border-radius: 5px;
                  background: #fff; font-size: 12px; cursor: pointer; white-space: nowrap; }
  .check-row    { display: flex; align-items: center; gap: 7px; font-weight: 400;
                  font-size: 12px; color: #374151; cursor: pointer; }
  .sub-field    { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .sub-field span { font-size: 12px; color: #6b7280; flex: none; }
  .sub-field select { flex: 1; }
  .divider      { border: none; border-top: 1px solid #e5e7eb; margin: 0; }
  .mt-4         { margin-top: 4px; }
  .section-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #6b7280; }
  input[type="range"] { width: 100%; accent-color: #6366f1; }
  .scheme-grid  { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }
  .scheme       { display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 5px 4px 4px;
                  border: 1px solid #e5e7eb; border-radius: 8px; background: #fff; cursor: pointer; }
  .scheme:hover { border-color: #a5b4fc; }
  .scheme-on    { border-color: #6366f1; box-shadow: 0 0 0 1px #6366f1; }
  .scheme-swatch { display: flex; align-items: center; justify-content: center; width: 100%; height: 30px; border-radius: 5px; }
  .scheme-swatch > span { display: flex; gap: 3px; padding: 4px 6px; border: 1px solid; border-radius: 4px; }
  .scheme-swatch i { display: block; width: 10px; height: 10px; border-radius: 50%; }
  .scheme-name  { font-size: 11px; color: #374151; }
  .logo-preview { position: relative; display: flex; align-items: center; justify-content: center; min-height: 56px;
                  padding: 8px; border: 1px dashed #d1d5db; border-radius: 8px; background: #fff; }
  .logo-preview img { max-width: 100%; object-fit: contain; }
  .logo-remove  { position: absolute; top: 4px; right: 4px; width: 20px; height: 20px; border: none; border-radius: 50%;
                  background: #111827cc; color: #fff; font-size: 10px; cursor: pointer; }
  .logo-actions { display: flex; gap: 6px; }
  .upload-btn   { flex: 1; height: 30px; border: 1px solid #d1d5db; border-radius: 6px; background: #fff;
                  font-size: 12px; font-weight: 600; color: #374151; cursor: pointer; }
  .upload-btn:hover:not(:disabled) { border-color: #6366f1; color: #4f46e5; }
  .check-off    { color: #9ca3af; cursor: default; }
  .err          { font-size: 11px; color: #dc2626; }
  .reset-btn    { align-self: flex-start; background: none; border: none; padding: 0; font-size: 12px;
                  color: #6b7280; text-decoration: underline; cursor: pointer; }
</style>
