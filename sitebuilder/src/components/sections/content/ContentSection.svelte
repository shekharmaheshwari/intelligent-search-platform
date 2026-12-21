<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  content: markdown text; settings width (narrow | normal | wide), align (left | center).
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import Block from '../parts/Block.svelte';
  import { str } from '../parts/content.js';
  import { renderMarkdown } from '../../../lib/helpers/markdown.js';
  export let section: Section;
  const WIDTH: Record<string, string> = { narrow: '620px', normal: '820px', wide: '100%' };
  $: html = renderMarkdown(section.content.markdown);
  $: w = WIDTH[str(section.style.settings.width)] ?? WIDTH.normal;
</script>

{#if html}
  <Block {section} name="isp-content">
    <!-- renderMarkdown escapes everything and emits only a fixed set of tags. -->
    <div class="md" style="--w:{w}" class:center={section.style.settings.align === 'center'}>{@html html}</div>
  </Block>
{/if}

<style>
  .md     { max-width:var(--w); font-size:16px; line-height:1.7; color:var(--text); }
  .center { margin:0 auto; text-align:center; }
  .md :global(h2), .md :global(h3) { font-family:var(--font-heading, inherit); line-height:1.2; margin:1.2em 0 0.4em; }
  .md :global(p)  { margin:0 0 1em; }
  .md > :global(:first-child) { margin-top:0; }
  .md > :global(:last-child)  { margin-bottom:0; }
  .md :global(a)  { color:var(--accent); }
  .md :global(code) { padding:1px 5px; border-radius:4px; background:var(--surface-sunken); font-size:0.9em; }
</style>
