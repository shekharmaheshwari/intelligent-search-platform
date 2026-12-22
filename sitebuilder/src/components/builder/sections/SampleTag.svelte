<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  Marks a section that still holds sample text.
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import { editingTemplate } from '../../../lib/controller/templateEditController.js';
  export let section: Section;
</script>

{#if section.placeholder && !$editingTemplate}<small class="tag">Sample: not live yet</small>{/if}

<style>
  .tag { display: inline-block; margin-left: 6px; padding: 1px 6px; border-radius: 999px; background: #fef3c7; color: #92400e; font-size: 11px; font-weight: 600; }
</style>
