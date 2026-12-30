<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The page footer, shared by the search page and the product page: the page's
  footer text, or "© year store".
-->
<script lang="ts">
  import type { PageConfig } from '../../lib/types.js';

  export let config: PageConfig;
  export let blockId = '';
</script>

<footer class="footer isp-footer" data-isp-block={blockId || undefined}>
  <span>{config.footer_text || `© ${new Date().getFullYear()} ${config.page_title}`}</span>
</footer>

<style>
  .footer { padding: 28px 32px; background: var(--footer-bg); border-top: 1px solid var(--border); color: var(--footer-fg);
            font-size: 13px; text-align: center; margin-top: auto; }
</style>
