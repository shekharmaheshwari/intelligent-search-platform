<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import type { ThemeConfig } from '../../../lib/types.js';
  import { defaultTheme } from '../../../lib/types.js';
  import { themeStyle, safeImage } from '../../../lib/helpers/themeHelper.js';
  import { patchTheme } from '../../../lib/stores/builderStore.js';

  export let accent_color: string;
  export let logo_text:    string;
  export let theme:        ThemeConfig = defaultTheme();
  /** Camera preview: off (Photo search unchecked), on, or faded when the index lacks image search. */
  export let camera: 'none' | 'on' | 'unavailable' = 'none';

  $: logo = safeImage(theme.logo_image);

  type Item = 'show_logo' | 'show_logo_text' | 'nav_search';
  /** Toggle one header item without selecting/dragging the block. */
  function toggle(e: Event, key: Item) {
    e.stopPropagation();
    patchTheme({ [key]: !theme[key] });
  }
</script>

<!-- Header preview. Every item stays visible here (hidden ones faded) so it can be switched back on. -->
<div class="block-preview" style={themeStyle(theme, accent_color)}>
  {#if theme.announcement.trim()}<div class="announce">{theme.announcement}</div>{/if}
  <div class="nav-preview">
    <span class="logo">
      {#if logo}
        <span class="item" class:off={!theme.show_logo}>
          <img src={logo} alt="" style="height:{Math.min(theme.logo_height, 40)}px" />
          <button class="eye" title={theme.show_logo ? 'Hide logo' : 'Show logo'}
                  aria-label={theme.show_logo ? 'Hide logo' : 'Show logo'}
                  on:click={e => toggle(e, 'show_logo')}>{theme.show_logo ? '👁' : '🚫'}</button>
        </span>
      {/if}
      <span class="item" class:off={!theme.show_logo_text}>
        <span>{logo_text || 'My Store'}</span>
        <button class="eye" title={theme.show_logo_text ? 'Hide store name' : 'Show store name'}
                aria-label={theme.show_logo_text ? 'Hide store name' : 'Show store name'}
                on:click={e => toggle(e, 'show_logo_text')}>{theme.show_logo_text ? '👁' : '🚫'}</button>
      </span>
    </span>
    <span class="item search-item" class:off={!theme.nav_search}>
      <span class="nav-search"><span class="ph">Search…</span>{#if camera !== 'none'}<span class="camera" class:unavailable={camera === 'unavailable'}
            title={camera === 'on' ? 'Search with a photo' : 'Image search isn’t enabled for this index in ISP — the camera won’t show until it is'}>📷</span>{/if}</span>
      <button class="eye" title={theme.nav_search ? 'Hide search bar' : 'Show search bar'}
              aria-label={theme.nav_search ? 'Hide search bar' : 'Show search bar'}
              on:click={e => toggle(e, 'nav_search')}>{theme.nav_search ? '👁' : '🚫'}</button>
    </span>
  </div>
</div>

<style>
  .block-preview { border-radius: 6px; overflow: hidden; font-family: var(--font); }
  .announce   { padding: 5px 12px; background: var(--announce-bg); color: var(--announce-fg); font-size: 11px; text-align: center; }
  .nav-preview {
    display: flex; align-items: center; gap: 20px; padding: 12px 20px;
    background: var(--nav-bg); color: var(--nav-fg); border-bottom: 1px solid var(--nav-border); font-size: 13px;
  }
  .logo       { display: flex; align-items: center; gap: 8px; font-weight: 800; font-size: 15px; flex: none; color: var(--nav-logo); }
  .logo img   { display: block; width: auto; max-width: 160px; object-fit: contain; }

  .item       { position: relative; display: inline-flex; align-items: center; border-radius: 6px;
                outline: 1px dashed transparent; outline-offset: 3px; transition: outline-color 0.15s, opacity 0.15s; }
  .item:hover { outline-color: color-mix(in srgb, var(--nav-fg) 45%, transparent); }
  /* fade the item itself, not its eye button */
  .off        { outline-color: color-mix(in srgb, var(--nav-fg) 45%, transparent); }
  .off > :not(.eye)       { opacity: 0.3; transition: opacity 0.15s; }
  .off:hover > :not(.eye) { opacity: 0.6; }
  .eye        { position: absolute; top: -10px; right: -10px; z-index: 2; display: none; width: 22px; height: 22px;
                padding: 0; border: 1px solid #e5e7eb; border-radius: 50%; background: #fff; box-shadow: 0 1px 4px #0003;
                font-size: 11px; line-height: 20px; cursor: pointer; }
  .item:hover .eye, .off .eye { display: block; }

  .search-item { margin-left: auto; width: 40%; }
  .nav-search { width: 100%; padding: 6px 12px; border-radius: var(--btn-radius); font-size: 12px;
                background: color-mix(in srgb, var(--nav-fg) 8%, var(--nav-bg)); color: var(--nav-fg); opacity: 0.75;
                display: flex; align-items: center; }
  .ph         { flex: 1; }
  .camera     { font-size: 12px; }
  .unavailable { opacity: 0.35; filter: grayscale(1); }
</style>
