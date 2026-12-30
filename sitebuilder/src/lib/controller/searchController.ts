// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
import { get } from 'svelte/store';
import {
  rawItems, total, totalPages, page, query, loading, error,
  facets, activeFilters, priceBands, sort, mode,
  suggestions, showSugg, activeSuggIdx,
  imageQuery, imageSearchAvailable, sortFields, tabs, activeTab, shownFacets, activeChat, sidebarColumn, PRICE_BANDS, priceAvailable,
  type FacetOption,
} from '../stores/searchStore.js';
import { ApiError } from '../repository/ispRepository.js';
import { recordImpressions, recordClick as _recordClick, sessionId } from './analyticsController.js';
import { getHistory, recordSearch, setAffinityDimensions } from '../services/actionHistoryService.js';
import { pushQueryToUrl, pushTabToUrl } from '../helpers/urlSync.js';
import { chatFor, effectiveCard, facetsFor, providerFor } from '../search/pageSource.js';
import type { ProviderResult, SearchProvider } from '../search/SearchProvider.js';
import type { FacetValue, PageConfig, SearchMode, SortKey, Suggestion } from '../types.js';

/** What this page searches (an index or a pipeline); null until init(). */
let provider: SearchProvider | null = null;
let pageCfg: PageConfig | null = null;
let perPage     = 12;
let priceField  = 'price';
/** Facet fields of the shown tab (the page's own on an index page). */
let facetFields: string[] = [];
/** Unscoped facet snapshot of the shown tab — fills values its facet_counts leaves out. */
let baseFacets: Record<string, FacetValue[]> = {};
/** Snapshots per pipeline tab ('' = the default tab; an index only uses ''). */
let baseByTab = new Map<string, Promise<Record<string, FacetValue[]>>>();
/** Pinned doc IDs from a picked suggestion; kept while that query is being paged/filtered. */
let pinned: string[] = [];
let requestSeq = 0;
/** Whether the pipeline page's sidebar layout has been worked out (once per page). */
let layoutDecided = false;
let sugTimer: ReturnType<typeof setTimeout> | null = null;

export function init(cfg: PageConfig, p: SearchProvider | null = providerFor(cfg)) {
  provider    = p;
  pageCfg     = cfg;
  perPage     = cfg.grid.per_page ?? 12;
  priceField  = effectiveCard(cfg).price_field || 'price';
  facetFields = cfg.facets;
  mode.set(cfg.features.search_mode);
  sortFields.set({ price: priceField });
  // Nothing picked on an earlier source carries over: the builder's preview calls
  // init() again when the page's source or search settings change.
  requestSeq++;                                   // an answer still on its way from the old source is dropped
  if (sugTimer) { clearTimeout(sugTimer); sugTimer = null; }
  pinned = [];
  activeFilters.set({});
  priceBands.set([]);
  imageQuery.set(null);
  sort.set('relevance');
  query.set('');
  page.set(1);
  facets.set({});
  rawItems.set([]);
  total.set(0);
  totalPages.set(0);
  error.set(null);
  loading.set(false);
  suggestions.set([]);
  showSugg.set(false);
  activeSuggIdx.set(-1);
  priceAvailable.set(false);
  imageSearchAvailable.set(false);
  tabs.set([]);
  activeTab.set(null);
  baseFacets = {};
  baseByTab = new Map();
  activeChat.set(null);
  // Best guess until every tab's facets are known: any facets chosen at all.
  layoutDecided = false;
  sidebarColumn.set(!!cfg.pipeline_id && (cfg.facets.length > 0
    || Object.values(cfg.tabs ?? {}).some(t => (t.facets?.length ?? 0) > 0)));
  showTab(null, {});
}

/**
 * A pipeline page has one layout for all tabs: a sidebar column if any tab has
 * filters (facet values to pick), none if no tab has. Reads each tab's unscoped
 * facets, which are cached and reused when the shopper switches tabs.
 */
async function decideSidebar(tabKeys: string[]) {
  const p = provider, cfg = pageCfg!;
  const hasFilters = await Promise.all(tabKeys.map(async key => {
    const base = await baseFacetsFor(key);
    return facetsFor(cfg, key, Object.keys(base)).some(f => (base[f] ?? []).length > 0);
  }));
  if (p === provider) sidebarColumn.set(hasFilters.some(Boolean));
}

/** Point the sidebar's facet fields and the chat at the tab now shown. */
function showTab(tab: string | null, base: Record<string, FacetValue[]>) {
  if (!pageCfg) return;
  facetFields = facetsFor(pageCfg, tab, Object.keys(base));
  shownFacets.set(facetFields);
  void updateChat(tab);
}

async function updateChat(tab: string | null) {
  const want = pageCfg ? chatFor(pageCfg, tab) : null;
  if (!want || !provider) { activeChat.set(null); return; }
  if (get(activeChat)?.indexId === want.indexId) return;     // same chat: keep the conversation
  const p = provider;
  const prepare = await p.cardMapper(tab);
  // Ignore it if the page or the tab has changed meanwhile.
  if (p !== provider || chatFor(pageCfg!, get(activeTab) ?? tab)?.indexId !== want.indexId) return;
  activeChat.set({ ...want, prepare });
}

/** The tab's unscoped facets, fetched once per tab (failures give none). */
function baseFacetsFor(tab: string | null) {
  const key = tab ?? '';
  let snap = baseByTab.get(key);
  if (!snap) {
    snap = provider ? provider.baseFacets(tab).catch(() => ({})) : Promise.resolve({});
    baseByTab.set(key, snap);
  }
  return snap;
}

function buildFilters(): Record<string, string[]> {
  const out: Record<string, string[]> = {};
  for (const [field, values] of Object.entries(get(activeFilters))) {
    if (values.length) out[field] = [...values];
  }
  // Price bands are numeric ranges ("a..b"), ORed by ISP within the field.
  const bands = get(priceBands);
  if (bands.length) {
    const ranges = PRICE_BANDS.filter(b => bands.includes(b.key)).map(b => b.range);
    out[priceField] = [...(out[priceField] ?? []), ...ranges];
  }
  return out;
}

/**
 * Facets for the sidebar: this search's counts, plus any value from the unscoped
 * snapshot that the scoped counts dropped (e.g. other values of a field you have
 * already filtered on), so selections can still be widened or removed.
 */
function mergeFacets(
  scoped: Record<string, FacetValue[]> | undefined,
  countsReliable = true,
): Record<string, FacetOption[]> {
  const active = get(activeFilters);
  const out: Record<string, FacetOption[]> = {};
  for (const field of facetFields) {
    const fromSearch = scoped?.[field];
    const base = baseFacets[field] ?? [];
    if (!fromSearch) {
      out[field] = base.map(v => ({ value: v.value, count: v.count }));
      continue;
    }
    const list: FacetOption[] = fromSearch.map(v => ({ value: v.value, count: countsReliable ? v.count : null }));
    const seen = new Set(list.map(v => v.value));
    const filtered = (active[field] ?? []).length > 0;
    for (const v of base) {
      if (!seen.has(v.value) && (filtered || !countsReliable)) { list.push({ value: v.value, count: null }); seen.add(v.value); }
    }
    for (const v of active[field] ?? []) {
      if (!seen.has(v)) { list.push({ value: v, count: 0 }); seen.add(v); }
    }
    out[field] = list;
  }
  return out;
}

/** Shopper-facing message for a failed search. */
function errorMessage(err: unknown, isImage: boolean): string {
  if (isImage) {
    if (err instanceof ApiError) {
      if (err.status === 429) return 'Too many photo searches — please wait a minute and try again.';
      if (err.status === 400 && /image/i.test(err.message) && !/not enabled|not supported/i.test(err.message)) {
        return "We couldn't read that photo. Try a JPEG or PNG picture.";
      }
    }
    return 'Photo search is unavailable right now. Try searching with words instead.';
  }
  if (err instanceof ApiError && err.status === 429) return 'Too many searches — please wait a moment and try again.';
  return 'Search is unavailable right now. Please try again.';
}

/**
 * Run a search. `q` is the submitted query; `pg` the page to fetch.
 * Pass `pinnedHits` when a suggestion with featured docs was picked.
 */
export async function load(q: string, pg = 1, opts: { pinnedHits?: string[] } = {}) {
  const p = provider;
  if (!p) return;
  const trimmed = q.trim();
  if (trimmed !== get(query)) pinned = [];
  if (opts.pinnedHits) pinned = opts.pinnedHits;

  const seq = ++requestSeq;
  const image = get(imageQuery);
  query.set(trimmed);
  page.set(pg);
  loading.set(true);
  error.set(null);
  pushQueryToUrl(trimmed);

  try {
    if (trimmed && !image) recordSearch(trimmed);
    const filters = buildFilters();
    const tab = get(activeTab);
    baseFacetsFor(tab);                           // fetched alongside the search, once per tab
    const raw: ProviderResult = image
      ? await p.searchByImage({ image: image.dataUrl, q: trimmed, page: pg, perPage, filters, tab })
      : await p.search({
          q: trimmed, mode: get(mode), filters, page: pg, perPage, tab,
          actionHistory: getHistory(), pinnedHits: pinned,
        });
    if (seq !== requestSeq) return;               // a newer search has started
    // The default tab's snapshot is also that tab's, by name.
    if (tab === null && raw.activeTab && !baseByTab.has(raw.activeTab)) {
      baseByTab.set(raw.activeTab, baseFacetsFor(null));
    }
    const base = await baseFacetsFor(raw.activeTab);
    if (seq !== requestSeq) return;
    baseFacets = base;
    showTab(raw.activeTab, base);
    if (raw.tabs.length && !layoutDecided) {
      layoutDecided = true;
      void decideSidebar(raw.tabs.map(t => t.key));
    }

    const docs = raw.docs;
    rawItems.set(docs);
    total.set(raw.found);
    // A pipeline's All tab serves only so many pages; don't offer the rest.
    const pages = Math.ceil(raw.found / perPage);
    totalPages.set(raw.maxPage ? Math.min(pages, raw.maxPage) : pages);
    tabs.set(raw.tabs);
    activeTab.set(raw.activeTab);
    // ISP computes hybrid facet_counts from the keyword leg only (e.g. 2 docs while
    // the hybrid results hold 30), so for hybrid text searches show every value
    // without counts rather than misleading ones.
    const countsReliable = !!image || !trimmed || get(mode) !== 'hybrid';
    facets.set(mergeFacets(raw.facetCounts, countsReliable));

    if (trimmed && docs.length && !image) {
      // Analytics are per index: a pipeline page records each source's hits under it.
      const offset = (pg - 1) * perPage;
      const bySource = new Map<string, { doc_id: string; rank: number }[]>();
      docs.forEach((doc, i) => {
        const src = p.sourceOf(doc);
        if (!src) return;
        if (!bySource.has(src)) bySource.set(src, []);
        bySource.get(src)!.push({ doc_id: doc.id ?? String(offset + i), rank: offset + i });
      });
      for (const [src, list] of bySource) recordImpressions(src, trimmed, list);
    }
  } catch (err) {
    if (seq !== requestSeq) return;
    error.set(errorMessage(err, !!image));
    rawItems.set([]);
    total.set(0);
    totalPages.set(0);
  } finally {
    if (seq === requestSeq) loading.set(false);
  }
}

/**
 * First search of a pipeline page, on the tab in the URL (a shopper coming back
 * from a product page). A tab the pipeline no longer has falls back to the default.
 */
export async function loadOnTab(q: string, tab: string) {
  if (!tab) return load(q);
  activeTab.set(tab);
  await load(q);
  if (get(error) && get(activeTab) === tab) {
    activeTab.set(null);
    pushTabToUrl(null);
    await load(q);
  }
}

/** Re-run the current query (after a filter/mode change), back on page 1. */
function reload() { load(get(query), 1); }

/**
 * Pipeline pages: show another tab, for the same query, from page 1. Filters
 * on fields the new tab doesn't offer are dropped — that source can't filter
 * on them, so it would be skipped and show nothing.
 */
export async function setTab(key: string) {
  if (key === get(activeTab)) return;
  activeTab.set(key);
  pushTabToUrl(key);
  const fields = facetsFor(pageCfg!, key, Object.keys(await baseFacetsFor(key)));
  if (get(activeTab) !== key) return;              // another tab was picked meanwhile
  activeFilters.update(f => Object.fromEntries(Object.entries(f).filter(([field]) => fields.includes(field))));
  reload();
}

export function goToPage(pg: number) {
  const last = get(totalPages);
  if (pg < 1 || (last && pg > last) || pg === get(page)) return;
  load(get(query), pg);
  if (typeof window !== 'undefined') window.scrollTo({ top: 0, behavior: 'smooth' });
}

export function recordClick(item: Record<string, any>, rank: number) {
  const src = provider?.sourceOf(item);
  if (src) _recordClick(src, get(query), item.id ?? '', rank);
}

/** Index id `item` came from ('' before the page's source is known). */
export function sourceOf(item: Record<string, any>): string {
  return provider?.sourceOf(item) ?? '';
}

/** Index the AI overview runs on for the current tab ('' = no overview). */
export function overviewIndex(tab: string | null): string {
  return provider?.overviewIndex(tab) ?? '';
}

export async function loadFacets() {
  if (!provider) return;
  const tab = get(activeTab);
  const base = await baseFacetsFor(tab);
  if (get(activeTab) !== tab) return;           // a search has since shown a tab; it set the facets
  baseFacets = base;
  // Only fill the sidebar if no search response has done it yet.
  facets.update(f => (Object.keys(f).length ? f : mergeFacets(undefined)));
}

/** Load the index's affinity dimensions so view events use the keys ISP personalises on. */
export async function loadAffinityDimensions() {
  if (!provider) return;
  try {
    setAffinityDimensions(await provider.affinityDimensions());
  } catch {
    setAffinityDimensions(null);      // fall back to legacy keys
  }
}

/** Show the price filter and price sorts only if the index has prices in the card's price field. */
export async function loadPriceAvailability() {
  const p = provider;
  priceAvailable.set(false);
  const ok = p ? await p.hasPrices(priceField).catch(() => false) : false;
  if (p === provider) priceAvailable.set(ok);
}

export async function loadImageSearchAvailability() {
  imageSearchAvailable.set(provider ? await provider.imageSearchAvailable() : false);
}

export function toggleFilter(field: string, value: string) {
  activeFilters.update(f => {
    const cur = f[field] ?? [];
    const next = cur.includes(value) ? cur.filter(v => v !== value) : [...cur, value];
    return { ...f, [field]: next };
  });
  reload();
}

export function togglePriceBand(key: string) {
  priceBands.update(b => (b.includes(key) ? b.filter(k => k !== key) : [...b, key]));
  reload();
}

export function clearFilters() {
  activeFilters.set({});
  priceBands.set([]);
  reload();
}

export function setMode(m: SearchMode) {
  mode.set(m);
  if (get(query)) reload();
}

/** Sorting reorders the current page client-side — no new request needed. */
export function setSort(s: SortKey) { sort.set(s); }

export function setImage(img: { dataUrl: string; name: string } | null, q: string) {
  imageQuery.set(img);
  load(q, 1);
}

export function debouncedSuggest(q: string) {
  if (sugTimer) clearTimeout(sugTimer);
  if (!q || q.length < 2) { suggestions.set([]); showSugg.set(false); return; }
  sugTimer = setTimeout(async () => {
    let s: Suggestion[] = [];
    try { s = provider ? await provider.suggestions(q, sessionId) : []; } catch { /* typeahead is best-effort */ }
    suggestions.set(s);
    showSugg.set(s.length > 0);
    activeSuggIdx.set(-1);
  }, 180);
}

export function cancelSuggest() {
  if (sugTimer) clearTimeout(sugTimer);
  closeSugg();
}

export function navigateSugg(dir: 1 | -1): Suggestion | null {
  const list = get(suggestions);
  if (!list.length) return null;
  const cur = get(activeSuggIdx);
  // Positions -1 (nothing highlighted, i.e. the typed text) … n-1, wrapping both ways.
  const n = list.length + 1;
  const next = ((cur + 1 + dir) % n + n) % n - 1;
  activeSuggIdx.set(next);
  return next === -1 ? null : list[next];
}

/** The suggestion whose text exactly matches what was typed, if any. */
export function matchSuggestion(text: string): Suggestion | undefined {
  const t = text.trim().toLowerCase();
  return get(suggestions).find(s => s.text.toLowerCase() === t);
}

export function closeSugg() {
  showSugg.set(false);
  activeSuggIdx.set(-1);
}
