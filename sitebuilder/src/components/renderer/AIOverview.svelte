<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  /**
   * AI overview above the grid. After each completed text search (page 1), streams
   * ISP POST /indexes/{id}/search/overview for the top hits. [n] citations open the
   * product's quick view. Renders nothing when ISP turns it off (409), skips it
   * (short/navigational query, no hits) or fails.
   */
  import { onDestroy } from 'svelte';
  import { rawItems, query, page, loading, imageQuery, quickViewItem } from '../../lib/stores/searchStore.js';
  import { streamSearchOverview, type OverviewEvent, type OverviewSource } from '../../lib/repository/ispRepository.js';

  export let indexId: string;
  export let accent:  string = '#6366f1';
  /** Whether a source opens the quick view (else its URL in a new tab). */
  export let quickView = true;

  const MAX_SOURCES = 6;

  let text = '';
  let sources: OverviewSource[] = [];
  let state: 'hidden' | 'loading' | 'streaming' | 'done' = 'hidden';
  let collapsed = false;
  let lastKey = '';
  let controller: AbortController | null = null;

  $: if (!$loading) maybeRun($query, $page, $rawItems, !!$imageQuery);

  function maybeRun(q: string, pg: number, docs: any[], isImage: boolean) {
    const ids = docs.slice(0, MAX_SOURCES).map(d => d.id).filter(Boolean);
    const key = `${indexId}|${q}|${isImage}|${ids.join(',')}`;
    if (key === lastKey) return;              // same results re-rendered — keep current overview
    lastKey = key;
    controller?.abort();
    text = ''; sources = []; collapsed = false;
    if (!q || isImage || pg !== 1 || ids.length === 0) { state = 'hidden'; return; }
    run(q, ids);
  }

  async function run(q: string, ids: string[]) {
    const ctrl = new AbortController();
    controller = ctrl;
    state = 'loading';
    try {
      await streamSearchOverview(indexId, q, ids, (e: OverviewEvent) => {
        if (ctrl.signal.aborted) return;
        if (e.type === 'sources')   sources = e.sources;
        else if (e.type === 'text') { text += e.content; state = 'streaming'; }
        else if (e.type === 'done') state = 'done';
        else state = 'hidden';                // skipped or error — shoppers just see the grid
      }, ctrl.signal);
      if (!ctrl.signal.aborted && state !== 'hidden') state = text ? 'done' : 'hidden';
    } catch {
      if (!ctrl.signal.aborted) state = 'hidden';
    }
  }

  onDestroy(() => controller?.abort());

  /** Split "foo [1] bar" into text and citation pieces — rendered as text, never HTML. */
  function segments(s: string): { cite?: OverviewSource; text: string }[] {
    return s.split(/(\[\d+\])/).filter(Boolean).map(part => {
      const m = part.match(/^\[(\d+)\]$/);
      return { cite: m ? sources.find(src => src.n === Number(m[1])) : undefined, text: part };
    });
  }

  function openSource(src: OverviewSource) {
    const doc = $rawItems.find(d => d.id === src.id);
    if (doc && quickView) quickViewItem.set(doc);
    else if (src.url) window.open(src.url, '_blank', 'noopener');
  }
</script>

{#if state !== 'hidden'}
  <section class="overview" style="--accent:{accent}" aria-live="polite">
    <header class="ov-head">
      <span class="ov-title">✦ AI Overview</span>
      {#if state === 'done'}
        <button class="ov-toggle" on:click={() => (collapsed = !collapsed)}>
          {collapsed ? 'Show more' : 'Show less'}
        </button>
      {/if}
    </header>

    {#if state === 'loading'}
      <div class="ov-skeleton"><span></span><span></span><span></span></div>
    {:else}
      <p class="ov-text" class:ov-collapsed={collapsed}>
        {#each segments(text) as seg}
          {#if seg.cite}
            <button class="ov-cite" title={seg.cite.title} on:click={() => seg.cite && openSource(seg.cite)}>{seg.cite.n}</button>
          {:else}{seg.text}{/if}
        {/each}
        {#if state === 'streaming'}<span class="ov-cursor">▍</span>{/if}
      </p>
      {#if sources.length && !collapsed}
        <ol class="ov-sources">
          {#each sources as src}
            <li><button class="ov-source" on:click={() => openSource(src)}><span class="ov-n">{src.n}</span>{src.title}</button></li>
          {/each}
        </ol>
      {/if}
    {/if}
  </section>
{/if}

<style>
  .overview     { background:var(--surface, #fff); border:1px solid var(--border, #e5e7eb); border-left:3px solid var(--accent);
                  border-radius:var(--radius-card, 10px); padding:14px 16px; margin-bottom:20px; }
  .ov-head      { display:flex; align-items:center; justify-content:space-between; margin-bottom:8px; }
  .ov-title     { font-size:13px; font-weight:700; color:var(--accent); }
  .ov-toggle    { background:none; border:none; font-size:12px; color:var(--text-muted, #6b7280); cursor:pointer; text-decoration:underline; }
  .ov-text      { margin:0; font-size:14px; line-height:1.6; color:var(--text, #1f2937); white-space:pre-wrap; }
  .ov-collapsed { display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
  .ov-cite      { display:inline-flex; align-items:center; justify-content:center; min-width:18px; height:18px;
                  padding:0 4px; margin:0 2px; border:none; border-radius:9px; background:var(--accent);
                  color:var(--on-accent, #fff); font-size:10px; font-weight:700; cursor:pointer; vertical-align:text-top; }
  .ov-cursor    { opacity:0.6; animation:blink 1s infinite; }
  @keyframes blink { 0%,100%{opacity:0.6} 50%{opacity:0} }
  .ov-sources   { list-style:none; margin:12px 0 0; padding:0; display:flex; flex-wrap:wrap; gap:6px; }
  .ov-source    { display:flex; align-items:center; gap:6px; max-width:260px; padding:5px 10px; border:1px solid var(--border, #e5e7eb);
                  border-radius:16px; background:var(--surface-sunken, #f9fafb); font-size:12px; color:var(--text, #374151); cursor:pointer;
                  white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .ov-source:hover { border-color:var(--accent); }
  .ov-n         { font-weight:700; color:var(--accent); }
  .ov-skeleton  { display:flex; flex-direction:column; gap:8px; }
  .ov-skeleton span { height:10px; border-radius:4px; background:linear-gradient(90deg,#f3f4f6,#e5e7eb,#f3f4f6);
                      background-size:200% 100%; animation:shimmer 1.2s infinite; }
  .ov-skeleton span:nth-child(2) { width:85%; }
  .ov-skeleton span:nth-child(3) { width:60%; }
  @keyframes shimmer { 0%{background-position:200% 0} 100%{background-position:-200% 0} }
</style>
