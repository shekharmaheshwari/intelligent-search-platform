<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->

<script lang="ts">
  /** Sidebar section listing pipelines. Emits ``open`` (id) and ``create``. */
  import { createEventDispatcher } from 'svelte';
  import type { PipelineRecord } from '../types';

  export let pipelines: PipelineRecord[] = [];
  export let selectedId: string | null = null;
  export let error = '';

  const dispatch = createEventDispatcher<{ open: string; create: void }>();
  let open = true;

  const sourceCount = (p: PipelineRecord) => {
    const n = p.sources.filter(s => s.enabled).length;
    return `${n} source${n === 1 ? '' : 's'}`;
  };
</script>

<div class="group">
  <div class="group-header">
    <button class="group-toggle" on:click={() => open = !open} aria-expanded={open}>
      <span class="chevron" class:open>›</span>
      <span class="group-label">Pipelines</span>
      <span class="group-count">{pipelines.length}</span>
    </button>
    <button class="add-btn" on:click={() => dispatch('create')} title="New pipeline" aria-label="New pipeline">+</button>
  </div>

  {#if open}
    {#if error}
      <p class="empty error">{error}</p>
    {:else if pipelines.length === 0}
      <div class="empty">
        <p>Search several sources through one API, with a tab per source.</p>
        <button class="add-link" on:click={() => dispatch('create')}>Create a pipeline →</button>
      </div>
    {:else}
      <ul class="list">
        {#each pipelines as p (p.id)}
          <li>
            <button class="item" class:active={selectedId === p.id}
                    aria-current={selectedId === p.id ? 'page' : undefined}
                    on:click={() => dispatch('open', p.id)}>
              <span class="name">{p.name}</span>
              <span class="meta">{sourceCount(p)}</span>
            </button>
          </li>
        {/each}
      </ul>
    {/if}
  {/if}
</div>

<style>
  .group { display: flex; flex-direction: column; border-top: 1px solid var(--border); }
  .group-header { display: flex; align-items: center; padding: 10px 10px 10px 12px; }
  .group-header:hover .add-btn, .add-btn:focus-visible { opacity: 1; }
  .group-toggle {
    flex: 1; display: flex; align-items: center; gap: 6px;
    background: none; border: none; cursor: pointer; padding: 0; min-width: 0;
  }
  .chevron { font-size: 14px; color: var(--text-6); line-height: 1; transition: transform 0.15s; display: inline-block; }
  .chevron.open { transform: rotate(90deg); }
  .group-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.7px; color: var(--text-5); }
  .group-toggle:hover .group-label { color: var(--text-3); }
  .group-count { font-size: 10px; color: var(--text-6); background: var(--bg-3); border-radius: 8px; padding: 1px 5px; margin-left: 2px; }
  .add-btn {
    background: none; border: none; color: var(--text-5); width: 20px; height: 20px; border-radius: 4px;
    font-size: 16px; line-height: 1; cursor: pointer; opacity: 0; transition: opacity 0.15s;
  }
  .add-btn:hover { background: var(--accent-dim); color: var(--accent); }
  .empty { padding: 0 16px 12px 28px; display: flex; flex-direction: column; gap: 6px; }
  .empty p, p.empty { margin: 0; font-size: 12px; color: var(--text-6); }
  p.error { color: var(--danger-text); }
  .add-link { background: none; border: none; color: var(--accent); font-size: 12px; cursor: pointer; padding: 0; text-align: left; }
  .list { list-style: none; margin: 0; padding: 0 6px 8px; }
  .item {
    width: 100%; display: flex; justify-content: space-between; align-items: center; gap: 8px;
    padding: 8px 10px 8px 22px; border: none; border-radius: 6px; background: none;
    color: var(--text-3); font-size: 13px; cursor: pointer; text-align: left;
  }
  .item:hover { background: var(--bg-hover); }
  .item.active { background: var(--accent-dim); color: var(--accent); font-weight: 600; }
  .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .meta { font-size: 11px; color: var(--text-6); flex-shrink: 0; }
</style>
