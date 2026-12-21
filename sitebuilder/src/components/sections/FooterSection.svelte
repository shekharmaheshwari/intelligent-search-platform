<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import type { Section } from '../../lib/layout/schema.js';
  import { pageView } from '../../lib/stores/pageViewStore.js';

  export let section: Section;

  $: text = (section.content.text as string | undefined) || `© ${new Date().getFullYear()} ${$pageView?.cfg.page_title ?? ''}`;
</script>

<footer class="footer isp-footer">
  <span>{text}</span>
</footer>

<style>
  .footer       { padding:28px 32px; background:var(--footer-bg); border-top:1px solid var(--border); color:var(--footer-fg);
                  font-size:13px; text-align:center; margin-top:auto; }
</style>
