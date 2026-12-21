<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  Draws one section with its renderer. The wrapper carries the section's stable
  attributes for styling (data-section, data-role, data-type, data-variant) and
  takes no box (display: contents), so it never changes layout.
-->
<script lang="ts">
  import type { Section } from '../../lib/layout/schema.js';
  import { componentFor } from './sectionComponents.js';
  import { previewMode } from '../../lib/stores/previewStore.js';

  export let section: Section;

  $: component = componentFor(section.type, section.style.variant);
</script>

{#if section.visible && component && (!section.placeholder || $previewMode)}
  <div class="isp-section" data-section={section.id} data-role={section.role}
       data-type={section.type} data-variant={section.style.variant} data-placeholder={section.placeholder || undefined}>
    <svelte:component this={component} {section} />
  </div>
{/if}

<style>
  .isp-section { display:contents; }
</style>
