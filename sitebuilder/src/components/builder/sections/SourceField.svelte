<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Where an ISP-powered section searches: an index, a pipeline, or (empty) the
  site's default source / the page's own. Value: {index_id} | {pipeline_id} | undefined.
-->
<script lang="ts">
  import { createEventDispatcher, onMount } from 'svelte';
  import { fetchIndexes } from '../../../lib/repository/ispRepository.js';
  import { fetchPipelines } from '../../../lib/repository/pipelineRepository.js';
  import type { ISPIndex, ISPPipeline } from '../../../lib/types.js';

  export let label: string;
  export let value: unknown;

  const dispatch = createEventDispatcher<{ change: unknown }>();
  let indexes: ISPIndex[] = [];
  let pipelines: ISPPipeline[] = [];
  let failed = false;

  $: v = (value && typeof value === 'object' ? value : {}) as { index_id?: string; pipeline_id?: string };
  $: current = v.index_id ? `i:${v.index_id}` : v.pipeline_id ? `p:${v.pipeline_id}` : '';

  onMount(async () => {
    try { [indexes, pipelines] = await Promise.all([fetchIndexes(), fetchPipelines()]); }
    catch { failed = true; }
  });

  function pick(e: Event) {
    const raw = (e.currentTarget as HTMLSelectElement).value;
    dispatch('change', !raw ? undefined : raw.startsWith('i:') ? { index_id: raw.slice(2) } : { pipeline_id: raw.slice(2) });
  }
</script>

<select aria-label={label} value={current} on:change={pick}>
  <option value="">Site default / this page's source</option>
  {#if current && !indexes.length && !pipelines.length}<option value={current}>{current.slice(2)}</option>{/if}
  {#if indexes.length}<optgroup label="Indexes">{#each indexes as i}<option value="i:{i.id}">{i.name || i.id}</option>{/each}</optgroup>{/if}
  {#if pipelines.length}<optgroup label="Pipelines">{#each pipelines as p}<option value="p:{p.id}">{p.name || p.slug}</option>{/each}</optgroup>{/if}
</select>
{#if failed}<span class="hint">Couldn't load indexes; the current choice is kept.</span>{/if}

<style>
  select { width: 100%; padding: 5px 8px; border: 1px solid #d1d5db; border-radius: 6px; font-size: 12px; }
  .hint  { font-size: 11px; color: #b45309; }
</style>
