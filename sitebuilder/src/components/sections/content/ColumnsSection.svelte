<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  columns: 2–4 stacks of sections side by side (children). Variants equal |
  wide-left | wide-right; settings gap (s|m|l), stack_below (tablet | mobile).
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import Block from '../parts/Block.svelte';
  import SectionHost from '../SectionHost.svelte';
  export let section: Section;

  const GAPS: Record<string, string> = { s: '12px', m: '24px', l: '48px' };
  $: cols = (section.children ?? []).slice(0, 4);
  $: tracks = cols.length === 2 && section.style.variant === 'wide-left' ? '2fr 1fr'
            : cols.length === 2 && section.style.variant === 'wide-right' ? '1fr 2fr'
            : `repeat(${cols.length || 1}, minmax(0, 1fr))`;
  $: gap = GAPS[String(section.style.settings.gap)] ?? GAPS.m;
  $: stackMobileOnly = section.style.settings.stack_below === 'mobile';
</script>

<Block {section} name="isp-columns">
  <div class="cols" class:mobile-only={stackMobileOnly} style="--tracks:{tracks}; --gap:{gap}">
    {#each cols as column, i}
      <div class="col isp-columns__column" data-column={i + 1}>
        {#each column as child (child.id)}<SectionHost section={child} />{/each}
      </div>
    {/each}
  </div>
</Block>

<style>
  .cols { display:grid; grid-template-columns:var(--tracks); gap:var(--gap); align-items:start; }
  .col  { min-width:0; display:flex; flex-direction:column; }
  @media (max-width:900px) { .cols:not(.mobile-only) { grid-template-columns:minmax(0, 1fr); } }
  @media (max-width:600px) { .cols { grid-template-columns:minmax(0, 1fr); } }
</style>
