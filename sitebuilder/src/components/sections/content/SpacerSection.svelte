<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  spacer: empty space; settings height (s | m | l | xl).
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  export let section: Section;
  const H: Record<string, string> = { s: '16px', m: '40px', l: '72px', xl: '120px' };
  $: h = H[String(section.style.settings.height)] ?? H.m;
</script>

<div class="isp-spacer" style="height:{h}" aria-hidden="true"></div>
