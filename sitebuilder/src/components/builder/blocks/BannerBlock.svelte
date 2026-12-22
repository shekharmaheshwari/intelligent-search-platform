<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  Banner on the builder canvas: the same banner the published page shows, in the page's colours.
-->
<script lang="ts">
  import type { ThemeConfig } from '../../../lib/types.js';
  import { defaultTheme } from '../../../lib/types.js';
  import { themeStyle } from '../../../lib/helpers/themeHelper.js';
  import { defaultBanner, type BannerContent } from '../../../lib/banner/banner.js';
  import PageBanner from '../../renderer/PageBanner.svelte';

  export let banner: BannerContent | undefined;
  export let accent_color: string;
  export let theme: ThemeConfig = defaultTheme();
</script>

<!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
<div class="banner-preview" style={themeStyle(theme, accent_color)} on:click|preventDefault>
  <PageBanner banner={{ ...defaultBanner(), ...banner }} />
</div>

<style>
  .banner-preview { padding: 2px 0; background: var(--bg); border-radius: 6px; }
</style>
