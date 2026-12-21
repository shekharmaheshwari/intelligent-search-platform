<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import type { Section } from '../../lib/layout/schema.js';

  export let section: Section;

  $: messages = ((section.content.messages as string[] | undefined) ?? []).filter(m => m?.trim());
</script>

{#if messages.length}
  <div class="announce isp-announcement" role="note">{messages[0]}</div>
{/if}

<style>
  .announce   { padding:9px max(var(--side-pad), 16px); background:var(--announce-bg); color:var(--announce-fg);
                font-size:13px; font-weight:500; text-align:center; line-height:1.4; }
</style>
