<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import type { ThemeConfig } from '../../../lib/types.js';
  import { defaultTheme } from '../../../lib/types.js';
  import { themeStyle } from '../../../lib/helpers/themeHelper.js';

  export let footer_text:  string;
  export let accent_color: string;
  export let theme:        ThemeConfig = defaultTheme();
</script>

<div class="block-preview footer-preview" style={themeStyle(theme, accent_color)}>
  <span class="footer-text">{footer_text || `© ${new Date().getFullYear()} My Store`}</span>
</div>

<style>
  .footer-preview {
    padding: 14px 20px; background: var(--footer-bg); border-top: 1px solid var(--border); border-radius: 6px;
    display: flex; align-items: center; justify-content: center; font-family: var(--font);
  }
  .footer-text { font-size: 12px; color: var(--footer-fg); }
</style>
