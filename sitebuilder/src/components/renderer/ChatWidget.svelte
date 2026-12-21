<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->
<script lang="ts">
  import { tick, onDestroy } from 'svelte';
  import type { ChatConfig, CardConfig, Suggestion } from '../../lib/types.js';
  import { streamChat, searchIndexPublic, fetchSuggestions } from '../../lib/repository/ispRepository.js';
  import { recordImpressions, recordClick, sessionId } from '../../lib/controller/analyticsController.js';
  import { getHistory, recordSearch, recordView } from '../../lib/services/actionHistoryService.js';
  import { quickViewItem } from '../../lib/stores/searchStore.js';
  import { allImages, formatPrice, inStock } from '../../lib/helpers/itemHelper.js';

  export let indexId:  string;
  export let chat:     ChatConfig;
  export let card:     CardConfig;
  export let accent:   string = '#6366f1';
  /** Product clicks open the page's quick-view modal instead of the product link. */
  export let quickView = false;
  /** Turns a product from this index into what `card` reads (a pipeline source's card mapping). */
  export let prepare: (doc: Record<string, any>) => Record<string, any> = doc => doc;

  /** Cards a direct (suggestion) search returns. */
  const SUGGESTION_RESULTS = 6;
  const SUGGEST_DEBOUNCE_MS = 280;

  type Message = {
    role:       'user' | 'assistant';
    content:    string;
    products?:  any[];
    streaming?: boolean;
    /** The user query this answer is for (click analytics). */
    query?:     string;
  };

  let open      = false;
  let input     = '';
  let messages: Message[] = [];
  let busy      = false;
  let scrollEl: HTMLElement;
  let inputEl:  HTMLInputElement;

  let suggestions: Suggestion[] = [];
  let highlightIdx = -1;
  let sugTimer: ReturnType<typeof setTimeout> | null = null;
  $: dropdownOpen = suggestions.length > 0 && !!input.trim();

  onDestroy(() => { if (sugTimer) clearTimeout(sugTimer); });

  async function scrollBottom() {
    await tick();
    scrollEl?.scrollTo({ top: scrollEl.scrollHeight, behavior: 'smooth' });
  }

  function updateLast(fn: (m: Message) => Message) {
    messages = [...messages.slice(0, -1), fn(messages[messages.length - 1])];
  }

  /** Prior turns for the request — including each answer's products, for follow-up context. */
  function historyForRequest(): { role: string; content: string; products?: any[] }[] {
    return messages
      .filter(m => !m.streaming)
      .map(m => ({ role: m.role, content: m.content, ...(m.products?.length ? { products: m.products } : {}) }));
  }

  function startTurn(q: string) {
    messages = [...messages,
      { role: 'user', content: q },
      { role: 'assistant', content: '', products: [], streaming: true, query: q },
    ];
    busy = true;
    scrollBottom();
  }

  function logProductImpressions(q: string, products: any[]) {
    if (products.length) recordImpressions(indexId, q, products.map((p, rank) => ({ doc_id: p.id ?? String(rank), rank })));
  }

  async function send(text = input) {
    const q = text.trim();
    if (!q || busy) return;
    input = '';
    closeDropdown();
    const history = historyForRequest();
    startTurn(q);
    try {
      await streamChat(indexId, q, history, ev => {
        if (ev.type === 'text')          updateLast(m => ({ ...m, content: m.content + (ev.content ?? '') }));
        else if (ev.type === 'products') updateLast(m => ({ ...m, products: (ev.products ?? []).map(prepare) }));
        else if (ev.type === 'error')    updateLast(m => ({ ...m, content: ev.content || 'Something went wrong.' }));
        scrollBottom();
      });
      logProductImpressions(q, messages[messages.length - 1].products ?? []);
    } catch {
      updateLast(m => ({ ...m, content: 'Connection error. Please check your network and try again.', products: [] }));
    } finally {
      updateLast(m => ({ ...m, streaming: false }));
      busy = false;
      scrollBottom();
    }
  }

  /**
   * A picked typeahead suggestion is a known catalog phrase, not a question —
   * route it straight to hybrid search instead of the LLM /chat endpoint.
   */
  async function sendSuggestionSearch(s: Suggestion) {
    closeDropdown();
    input = '';
    if (s.mode === 'link' && s.url) { window.location.href = s.url; return; }
    const q = s.text.trim();
    if (!q || busy) return;
    startTurn(q);
    try {
      const data = await searchIndexPublic(indexId, {
        q, mode: 'hybrid', filters: {}, page: 1, perPage: SUGGESTION_RESULTS,
        actionHistory: getHistory(),
        pinnedHits: s.featured_doc_ids,
      });
      const products = data.hits.map(h => prepare(h.document));
      recordSearch(q);
      logProductImpressions(q, products);
      updateLast(m => ({
        ...m,
        content: products.length ? `Showing results for “${q}”:` : `No matches found for “${q}”.`,
        products,
      }));
    } catch {
      updateLast(m => ({ ...m, content: 'Connection error. Please check your network and try again.', products: [] }));
    } finally {
      updateLast(m => ({ ...m, streaming: false }));
      busy = false;
      scrollBottom();
    }
  }

  function clearChat() {
    if (busy) return;
    messages = [];
    closeDropdown();
    inputEl?.focus();
  }

  // ── Typeahead ─────────────────────────────────────────────────────────────
  function onInput() {
    if (!chat.suggestions) return;
    if (sugTimer) clearTimeout(sugTimer);
    const q = input.trim();
    if (q.length < 2) { suggestions = []; return; }
    sugTimer = setTimeout(async () => {
      try { suggestions = await fetchSuggestions(indexId, q, sessionId); } catch { suggestions = []; }
      highlightIdx = -1;
    }, SUGGEST_DEBOUNCE_MS);
  }

  function closeDropdown() {
    if (sugTimer) clearTimeout(sugTimer);
    suggestions = [];
    highlightIdx = -1;
  }

  function onKey(e: KeyboardEvent) {
    if (dropdownOpen) {
      if (e.key === 'ArrowDown') { e.preventDefault(); highlightIdx = Math.min(highlightIdx + 1, suggestions.length - 1); return; }
      if (e.key === 'ArrowUp')   { e.preventDefault(); highlightIdx = Math.max(highlightIdx - 1, -1); return; }
      if (e.key === 'Escape')    { closeDropdown(); return; }
      if (e.key === 'Enter' && !e.shiftKey && highlightIdx >= 0) {
        e.preventDefault();
        sendSuggestionSearch(suggestions[highlightIdx]);
        return;
      }
    }
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); }
  }

  // ── Products ──────────────────────────────────────────────────────────────
  /** One carousel per confirmed intent (`label`), in first-seen order; unlabeled → one group. */
  function groupByLabel(products: any[]): { label: string | null; items: any[] }[] {
    const groups: { label: string | null; items: any[] }[] = [];
    const byLabel = new Map<string | null, any[]>();
    for (const p of products) {
      const key = p.label ?? null;
      if (!byLabel.has(key)) { const list: any[] = []; byLabel.set(key, list); groups.push({ label: key, items: list }); }
      byLabel.get(key)!.push(p);
    }
    return groups;
  }

  function truncate(text: string, max: number): string {
    if (text.length <= max) return text;
    return text.slice(0, max).replace(/\s+\S*$/, '') + '…';
  }

  /**
   * When ISP's LLM answers are switched off, the reply has cards but no text —
   * show the cards' indexing-time summaries in the bubble instead of leaving it empty.
   */
  function summaryText(products: any[] | undefined): string {
    return (products ?? [])
      .filter(p => p.summary)
      .map(p => `${p.title ?? ''}\n${truncate(String(p.summary), 200)}`)
      .join('\n\n');
  }

  function onProductClick(e: MouseEvent, p: any, rank: number, q: string | undefined) {
    if (p.id) recordClick(indexId, q ?? '', p.id, rank);
    recordView(p, card);
    if (quickView && !(e.metaKey || e.ctrlKey || e.shiftKey)) {
      e.preventDefault();
      quickViewItem.set(p);
    }
  }

  function pickStarter(s: string) { send(s); }
</script>

<!-- Floating toggle button -->
<button class="chat-fab isp-chat__button" on:click={() => (open = !open)}
        aria-label={open ? 'Close chat' : 'Open chat assistant'} aria-expanded={open}>
  {#if open}✕{:else}💬{/if}
</button>

{#if open}
  <div class="chat-panel isp-chat" role="dialog" aria-label={chat.title || 'Assistant'}>
    <div class="chat-header isp-chat__header">
      <span class="chat-title">{chat.title || 'Assistant'}</span>
      <div class="chat-header-btns">
        {#if messages.length}
          <button class="chat-hbtn" on:click={clearChat} disabled={busy} title="Start a new conversation">New chat</button>
        {/if}
        <button class="chat-hbtn chat-close" on:click={() => (open = false)} aria-label="Close chat">✕</button>
      </div>
    </div>

    <div class="chat-messages" bind:this={scrollEl}>
      {#if messages.length === 0}
        <div class="chat-empty">
          <p class="chat-greeting">Hi! Ask me anything about our products.</p>
          {#if chat.starters?.length}
            <div class="starters">
              {#each chat.starters as s}
                <button class="starter" on:click={() => pickStarter(s)}>{s}</button>
              {/each}
            </div>
          {/if}
        </div>
      {/if}

      {#each messages as msg}
        <div class="msg-wrap" class:msg-user={msg.role === 'user'} class:msg-assistant={msg.role === 'assistant'}>
          {#if msg.role === 'assistant'}
            {@const bubble = msg.content || (!msg.streaming ? summaryText(msg.products) : '')}
            <div class="assistant-col">
              {#if bubble || msg.streaming}
                <div class="msg-bubble assistant-bubble">
                  {#if bubble}
                    <p class="msg-text">{bubble}{#if msg.streaming}<span class="cursor">▍</span>{/if}</p>
                  {:else}
                    <span class="typing"><span></span><span></span><span></span></span>
                  {/if}
                </div>
              {/if}

              {#if msg.products?.length}
                {@const all = msg.products}
                {#each groupByLabel(all) as group}
                  {#if group.label}<p class="group-label">{group.label}</p>{/if}
                  <div class="carousel">
                    {#each group.items as p}
                      {@const img = allImages(p, card.image_field)[0] ?? ''}
                      {@const price = formatPrice(p[card.price_field] ?? p.price)}
                      <a class="chat-card" href={p.url || undefined} target="_blank" rel="noopener noreferrer"
                         on:click={e => onProductClick(e, p, all.indexOf(p), msg.query)}>
                        <div class="chat-card-img">
                          {#if img}<img src={img} alt={p.title ?? ''} loading="lazy" />{:else}📦{/if}
                        </div>
                        <div class="chat-card-info">
                          {#if p.manufacturer}<p class="chat-card-sub">{p.manufacturer}</p>{/if}
                          <p class="chat-card-title">{p.title ?? ''}</p>
                          <div class="chat-card-foot">
                            {#if card.show_price && price}<span class="chat-card-price">{price}</span>{/if}
                            {#if card.show_in_stock && !inStock(p)}<span class="chat-card-out">Out of stock</span>{/if}
                          </div>
                        </div>
                      </a>
                    {/each}
                  </div>
                {/each}
              {/if}
            </div>
          {:else}
            <div class="msg-bubble user-bubble">{msg.content}</div>
          {/if}
        </div>
      {/each}
    </div>

    <div class="chat-input-row">
      {#if dropdownOpen}
        <ul class="chat-sugg" role="listbox">
          {#each suggestions as s, i}
            <li>
              <button class="chat-sugg-item" class:chat-sugg-on={i === highlightIdx}
                      role="option" aria-selected={i === highlightIdx}
                      on:mousedown|preventDefault={() => sendSuggestionSearch(s)}
                      on:mouseover={() => (highlightIdx = i)} on:focus={() => (highlightIdx = i)}>
                🔍 {s.text}{#if s.mode === 'link'} <span class="sugg-link">↗</span>{/if}
              </button>
            </li>
          {/each}
        </ul>
      {/if}
      <input
        class="chat-input"
        type="text"
        placeholder={chat.placeholder || 'Ask anything…'}
        aria-label="Message"
        bind:this={inputEl}
        bind:value={input}
        on:input={onInput}
        on:keydown={onKey}
        on:blur={() => setTimeout(closeDropdown, 150)}
        disabled={busy}
        autocomplete="off"
      />
      <button class="chat-send" on:click={() => send()} disabled={busy || !input.trim()} aria-label="Send">
        →
      </button>
    </div>
  </div>
{/if}

<style>
  /* FAB */
  .chat-fab  { position:fixed; bottom:24px; right:24px; width:52px; height:52px; border-radius:50%;
               border:none; background:var(--accent); color:#fff; font-size:20px; cursor:pointer; z-index:300;
               box-shadow:0 4px 16px #0003; display:flex; align-items:center; justify-content:center;
               transition:transform 0.15s; }
  .chat-fab:hover { transform:scale(1.08); }

  /* Panel */
  .chat-panel  { position:fixed; bottom:88px; right:24px; width:380px; max-width:calc(100vw - 48px);
                 height:560px; max-height:calc(100vh - 120px); background:#fff; border-radius:16px;
                 box-shadow:0 12px 40px #0002; z-index:300; display:flex; flex-direction:column;
                 overflow:hidden; }

  .chat-header { display:flex; align-items:center; justify-content:space-between;
                 padding:14px 16px; background:var(--accent); color:#fff; flex-shrink:0; }
  .chat-title  { font-size:15px; font-weight:700; }
  .chat-header-btns { display:flex; gap:6px; }
  .chat-hbtn   { background:rgba(255,255,255,0.2); border:none; color:#fff; height:26px; padding:0 8px;
                 border-radius:6px; cursor:pointer; font-size:12px; }
  .chat-hbtn:disabled { opacity:0.5; cursor:not-allowed; }
  .chat-close  { width:26px; padding:0; font-size:13px; }

  /* Messages */
  .chat-messages { flex:1; overflow-y:auto; padding:16px; display:flex; flex-direction:column; gap:12px; }
  .chat-empty    { display:flex; flex-direction:column; gap:12px; }
  .chat-greeting { font-size:14px; color:#374151; margin:0; }
  .starters      { display:flex; flex-direction:column; gap:6px; }
  .starter       { text-align:left; padding:9px 13px; border:1.5px solid var(--accent); border-radius:8px;
                   background:#fff; color:var(--accent); font-size:13px; cursor:pointer; }
  .starter:hover { background:#f5f3ff; }

  .msg-wrap        { display:flex; }
  .msg-user        { justify-content:flex-end; }
  .msg-assistant   { justify-content:flex-start; }
  .assistant-col   { display:flex; flex-direction:column; gap:8px; max-width:100%; min-width:0; }
  .msg-bubble      { max-width:85%; border-radius:12px; padding:10px 13px; font-size:13px; line-height:1.5; }
  .user-bubble     { background:var(--accent); color:#fff; border-radius:12px 12px 2px 12px; }
  .assistant-bubble{ background:#f3f4f6; color:#111; border-radius:12px 12px 12px 2px; align-self:flex-start; }
  .msg-text        { margin:0; white-space:pre-wrap; }
  .cursor          { opacity:0.6; animation:blink 1s infinite; }
  @keyframes blink { 0%,100%{opacity:0.6} 50%{opacity:0} }

  .typing       { display:flex; gap:4px; align-items:center; padding:4px 2px; }
  .typing span  { width:7px; height:7px; background:#9ca3af; border-radius:50%; animation:bounce 1.2s infinite; }
  .typing span:nth-child(2) { animation-delay:0.2s; }
  .typing span:nth-child(3) { animation-delay:0.4s; }
  @keyframes bounce { 0%,80%,100%{transform:scale(0.8);opacity:0.5} 40%{transform:scale(1.1);opacity:1} }

  /* Product carousels */
  .group-label   { margin:4px 0 0; font-size:11px; font-weight:700; text-transform:uppercase;
                   letter-spacing:0.05em; color:#6b7280; }
  .carousel      { display:flex; gap:8px; overflow-x:auto; padding-bottom:6px; scroll-snap-type:x mandatory; }
  .chat-card     { flex:none; width:136px; scroll-snap-align:start; display:flex; flex-direction:column;
                   text-decoration:none; color:inherit; background:#fff; border:1px solid #e5e7eb;
                   border-radius:10px; overflow:hidden; cursor:pointer; transition:box-shadow 0.15s; }
  .chat-card:hover { box-shadow:0 2px 10px #0002; }
  .chat-card-img { height:96px; background:#f8f8f8; display:flex; align-items:center; justify-content:center; font-size:24px; }
  .chat-card-img img { width:100%; height:100%; object-fit:contain; padding:6px; }
  .chat-card-info  { padding:8px; display:flex; flex-direction:column; gap:3px; min-width:0; }
  .chat-card-sub   { margin:0; font-size:10px; color:#9ca3af; }
  .chat-card-title { margin:0; font-size:12px; font-weight:600; color:#111;
                     overflow:hidden; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; }
  .chat-card-foot  { display:flex; align-items:center; justify-content:space-between; gap:4px; }
  .chat-card-price { font-size:12px; font-weight:700; color:var(--accent); }
  .chat-card-out   { font-size:10px; color:#dc2626; }

  /* Input + typeahead */
  .chat-input-row { position:relative; display:flex; gap:0; padding:12px; border-top:1px solid #e5e7eb; flex-shrink:0; }
  .chat-input     { flex:1; min-width:0; padding:10px 13px; border:1.5px solid #e5e7eb; border-radius:8px 0 0 8px;
                    font-size:13px; outline:none; font-family:inherit; }
  .chat-input:focus { border-color:var(--accent); }
  .chat-send      { padding:10px 16px; border:none; background:var(--accent); color:#fff; border-radius:0 8px 8px 0;
                    font-size:16px; cursor:pointer; }
  .chat-send:disabled { opacity:0.4; cursor:not-allowed; }
  .chat-sugg      { position:absolute; left:12px; right:12px; bottom:100%; margin:0 0 4px; padding:4px 0;
                    list-style:none; background:#fff; border:1px solid #e5e7eb; border-radius:8px;
                    box-shadow:0 -4px 16px #0001; max-height:220px; overflow-y:auto; }
  .chat-sugg-item { width:100%; text-align:left; padding:8px 12px; background:none; border:none;
                    font-size:13px; color:#111; cursor:pointer; }
  .chat-sugg-on, .chat-sugg-item:hover { background:#f5f3ff; }
  .sugg-link      { color:#9ca3af; }

  @media (max-width:600px) {
    .chat-panel { right:0; bottom:0; width:100vw; max-width:100vw; height:75vh;
                  border-radius:16px 16px 0 0; }
    .chat-fab   { bottom:16px; right:16px; }
  }
</style>
