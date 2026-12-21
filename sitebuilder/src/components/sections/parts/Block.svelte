<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Frame of a content section: full width in lead/tail (content kept to the page
  width), flush inside main and inside columns. Optional title (h2).
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  export let section: Section;
  /** BEM block, e.g. "isp-feature-cards". */
  export let name: string;
  export let title = '';

  $: flush = section.region === 'main';
  $: nested = !section.region;          // inside a columns container
</script>

<section class="block {name} {name}--{section.style.variant}" class:flush class:nested>
  <div class="inner">
    {#if title}<h2 class="title {name}__title">{title}</h2>{/if}
    <slot />
  </div>
</section>

<style>
  /* Same width and side padding as the main column, so every region lines up. */
  .block  { box-sizing:border-box; width:100%; max-width:var(--content-max); margin:0 auto; padding:var(--section-pad) var(--side-pad); color:var(--text); }
  .flush  { max-width:none; padding:0 0 var(--section-pad); }
  .nested { max-width:none; padding:0; }
  @media (max-width:900px) { .block:not(.flush):not(.nested) { padding:var(--section-pad) min(var(--side-pad), 24px); } }
  @media (max-width:600px) { .block:not(.flush):not(.nested) { padding:16px min(var(--side-pad), 16px); } }
  .title { margin:0 0 18px; font-family:var(--font-heading, inherit); font-size:clamp(20px, 2.4vw, 28px); font-weight:800; letter-spacing:-0.01em; }
</style>
