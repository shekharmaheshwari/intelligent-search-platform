// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
import { writable, derived } from 'svelte/store';
import type { Suggestion, SearchMode, SortKey } from '../types.js';
import type { SearchTab } from '../search/SearchProvider.js';

/** A facet option; `count` is null when ISP gave no count for it in the current search. */
export type FacetOption = { value: string; count: number | null };

export interface ImageQuery {
  /** Resized JPEG data URL sent to ISP and shown as the preview. */
  dataUrl: string;
  name:    string;
}

/** Results exactly as ISP ranked them (sorting is applied in `items`). */
export const rawItems      = writable<any[]>([]);
export const total         = writable(0);
export const totalPages    = writable(0);
export const page          = writable(1);
/** The query the current results were fetched for (not the live input text). */
export const query         = writable('');
export const loading       = writable(false);
export const error         = writable<string | null>(null);
export const facets        = writable<Record<string, FacetOption[]>>({});
export const activeFilters = writable<Record<string, string[]>>({});
/** Selected price-band keys (see PRICE_BANDS). */
export const priceBands    = writable<string[]>([]);
export const sort          = writable<SortKey>('relevance');
export const mode          = writable<SearchMode>('hybrid');
export const suggestions   = writable<Suggestion[]>([]);
export const showSugg      = writable(false);
export const activeSuggIdx = writable(-1);
/** Photo attached to the search box; while set, searches rank by visual similarity. */
export const imageQuery    = writable<ImageQuery | null>(null);
export const imageSearchAvailable = writable(false);
/** Pipeline pages: a tab per source (plus "All"), each with its result count. Empty for an index. */
export const tabs          = writable<SearchTab[]>([]);
/** Tab the results are for (`null` until the first pipeline search answers). */
export const activeTab     = writable<string | null>(null);
/**
 * Pipeline pages: keep the sidebar column on every tab. True when any tab has
 * filters, so switching tabs never shifts the layout; false when none has.
 */
export const sidebarColumn = writable(false);
/** Facet fields the sidebar shows (per tab on a pipeline page). */
export const shownFacets = writable<string[]>([]);
/** The chat on the shown tab: which index answers, its settings, and how its products become cards. */
export const activeChat = writable<{
  indexId: string;
  chat:    import('../types.js').ChatConfig;
  prepare: (doc: Record<string, any>) => Record<string, any>;
} | null>(null);
/** Item shown in the quick-view modal. */
export const quickViewItem = writable<Record<string, any> | null>(null);

/** Highest price a band reaches, and a range matching any price (used to check an index has prices). */
const PRICE_MAX = 999999999;
export const PRICE_ANY = `0..${PRICE_MAX}`;
/**
 * Whether the page's index has prices. The price filter and price sorts are
 * hidden until a check finds some (a website index, say, has none).
 */
export const priceAvailable = writable(false);

/**
 * Price bands sent to ISP as inclusive Typesense ranges. Bounds must be whole
 * numbers — decimal bounds match nothing on int price fields — so adjacent
 * bands share their boundary price.
 */
export const PRICE_BANDS: { key: string; label: string; range: string }[] = [
  { key: '0-20',    label: '$0 – $20',     range: '0..20' },
  { key: '20-50',   label: '$20 – $50',    range: '20..50' },
  { key: '50-100',  label: '$50 – $100',   range: '50..100' },
  { key: '100-200', label: '$100 – $200',  range: '100..200' },
  { key: '200-500', label: '$200 – $500',  range: '200..500' },
  { key: '500+',    label: '$500 and up',  range: `500..${PRICE_MAX}` },
];

/** Price-config used by `items` to sort; set by the controller's init(). */
export const sortFields = writable<{ price: string }>({ price: 'price' });

function num(doc: Record<string, any>, field: string): number | null {
  let v = doc[field];
  if (v == null && doc.metadata) {
    try {
      const meta = typeof doc.metadata === 'string' ? JSON.parse(doc.metadata) : doc.metadata;
      v = meta?.[field];
    } catch { /* malformed metadata */ }
  }
  const n = Number(v);
  return v == null || Number.isNaN(n) ? null : n;
}

/**
 * Current page of results in the chosen order. ISP's public search has no sort
 * parameter, so price/popularity sorting reorders the page that was returned.
 * Relevance keeps ISP's order — it already includes personalisation, boost
 * rules, pinned hits and hybrid fusion.
 */
export const items = derived([rawItems, sort, sortFields], ([$raw, $sort, $f]) => {
  if ($sort === 'relevance') return $raw;
  const key = $sort === 'popularity' ? 'popularity' : $f.price;
  const dir = $sort === 'price_asc' ? 1 : -1;
  return [...$raw].sort((a, b) => {
    const x = num(a, key), y = num(b, key);
    if (x == null && y == null) return 0;
    if (x == null) return 1;          // missing values always last
    if (y == null) return -1;
    return (x - y) * dir;
  });
});
