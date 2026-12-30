<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  How a placed field looks: its style and, optionally, its label on this page.
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import { STYLES, type PdpPlacement, type PdpStyle } from '../../../lib/pdp/pdpTypes.js';

  export let field: PdpPlacement;
  /** ISP's label for the field. */
  export let ispLabel: string;

  const dispatch = createEventDispatcher<{ style: PdpStyle; label: string }>();
  const pick = (e: Event) => dispatch('style', (e.currentTarget as HTMLSelectElement).value as PdpStyle);
</script>

<div class="opts">
  <select aria-label={`Style for ${field.name}`} value={field.style} on:change={pick}>
    {#each STYLES as s}<option value={s.key}>{s.label}</option>{/each}
  </select>
  <input type="text" maxlength="60" placeholder={ispLabel} value={field.label}
         aria-label={`Label for ${field.name} on this page`}
         on:input={e => dispatch('label', e.currentTarget.value)} />
</div>

<style>
  .opts { display: flex; gap: 6px; padding: 6px 10px 8px; }
  select, input { flex: 1; min-width: 0; padding: 5px 6px; border: 1px solid #d1d5db; border-radius: 6px;
                  font-size: 11.5px; background: #fff; color: #111; font-family: inherit; }
</style>
