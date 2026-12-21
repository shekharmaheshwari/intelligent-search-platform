// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Product rails (docs/style.md §6.2): each rail runs one search against its
 * `source` (or the site's default source) when the page is rendered.
 *
 * Bounds: at most 4 rails, run together; 1.5 s per request; 2.5 s for all of
 * them — rails not done by then are left out (their result still fills the
 * cache for the next visitor). A failed, timed-out or empty rail is hidden.
 * Requests carry no cookies, session or shopper history, so results are the
 * same for everyone and are cached for 60 s (then served stale while refreshing).
 */
import type { CardConfig } from '../types.js';
import type { Section } from '../layout/schema.js';
import type { Source } from '../sites/types.js';
import { RAIL_COUNT_MAX, RAIL_TYPE } from '../layout/rails.js';
import { PIPELINE_CARD, toDocument } from '../search/PipelineSearchProvider.js';
import { SwrCache } from './railCache.js';

export const RAIL_LIMITS = { rails: 4, requestMs: 1500, budgetMs: 2500, ttlMs: 60_000, maxStaleMs: 600_000 } as const;
export const RAIL_DEFAULT_COUNT = 8;

/** What a rail renders: cards (under PIPELINE_CARD field names) and its "Shop all" link. */
export interface RailData { items: Record<string, unknown>[]; shopAll: string }
export type Rails = Record<string, RailData>;

export interface RailContext {
  api:            string;
  sections:       Section[];
  defaultSource?: Source | null;
  /** The site's search page and its source; "Shop all" needs both, with the same source. */
  searchPath?:    string;
  searchSource?:  Partial<Record<'index_id' | 'pipeline_id', string>>;
  /** Field names for cards from an index source (the page's card settings). */
  card:           Pick<CardConfig, 'image_field' | 'title_field' | 'price_field' | 'subtitle_field' | 'badge_field' | 'url_field'>;
  fetchFn?:       typeof fetch;
  onError?:       (sectionId: string, reason: string) => void;
}

const cache = new SwrCache<Record<string, unknown>[]>({ ttl: RAIL_LIMITS.ttlMs, maxStale: RAIL_LIMITS.maxStaleMs, maxEntries: 500 });
export const clearRailCache = () => cache.clear();

/** Visible rails on the page, top level and inside columns, in page order. */
export function findRails(sections: Section[]): Section[] {
  const out: Section[] = [];
  const walk = (list: Section[]) => {
    for (const s of list) {
      if (!s.visible) continue;
      if (s.type === RAIL_TYPE) out.push(s);
      for (const col of s.children ?? []) walk(col);
    }
  };
  walk(sections);
  return out.slice(0, RAIL_LIMITS.rails);
}

export function railSource(s: Section, fallback?: Source | null): { index_id?: string; pipeline_id?: string } | null {
  const own = s.content.source as Source | undefined;
  const src = own && (own.index_id || own.pipeline_id) ? own : fallback;
  if (!src) return null;
  return src.index_id ? { index_id: src.index_id } : src.pipeline_id ? { pipeline_id: src.pipeline_id } : null;
}

export interface RailQuery { q: string; filters: Record<string, string[]>; count: number }

export function railQuery(s: Section): RailQuery {
  const c = s.content;
  const n = Number(c.count);
  const filters = (c.filters && typeof c.filters === 'object' ? c.filters : {}) as Record<string, string[]>;
  return {
    q:       typeof c.query === 'string' ? c.query.trim().slice(0, 200) : '',
    filters: Object.fromEntries(Object.entries(filters).filter(([, v]) => Array.isArray(v) && v.length)),
    count:   Number.isInteger(n) && n >= 1 ? Math.min(n, RAIL_COUNT_MAX) : RAIL_DEFAULT_COUNT,
  };
}

const STOCK_FIELDS = ['in_stock', 'inventory_quantity', 'stock_quantity'];

/** Keep only what a card shows, under PIPELINE_CARD names. */
function slimIndexDoc(doc: Record<string, any>, card: RailContext['card']): Record<string, unknown> {
  const pick = (f: string) => (f ? doc[f] : undefined);
  const out: Record<string, unknown> = {
    id: doc.id,
    [PIPELINE_CARD.title_field]: pick(card.title_field), [PIPELINE_CARD.price_field]: pick(card.price_field),
    [PIPELINE_CARD.image_field]: pick(card.image_field), [PIPELINE_CARD.subtitle_field]: pick(card.subtitle_field),
    [PIPELINE_CARD.badge_field]: pick(card.badge_field), [PIPELINE_CARD.url_field]: pick(card.url_field),
  };
  for (const f of STOCK_FIELDS) if (doc[f] !== undefined) out[f] = doc[f];
  return out;
}

function slimPipelineHit(hit: any): Record<string, unknown> {
  const d = toDocument(hit);
  const out: Record<string, unknown> = { id: d.id };
  for (const f of Object.values(PIPELINE_CARD)) out[f] = d[f];
  for (const f of STOCK_FIELDS) if (d[f] !== undefined) out[f] = d[f];
  return out;
}

async function search(ctx: RailContext, src: { index_id?: string; pipeline_id?: string }, q: RailQuery) {
  const path = src.index_id
    ? `/v1/indexes/${encodeURIComponent(src.index_id)}/search/public`
    : `/v1/pipelines/${encodeURIComponent(src.pipeline_id!)}/search/public`;
  const res = await (ctx.fetchFn ?? fetch)(`${ctx.api}${path}`, {
    method: 'POST',
    // No cookies, auth or shopper history: the same results for every visitor.
    credentials: 'omit',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ q: q.q || '*', mode: q.q ? 'hybrid' : 'lexical', page: 1, per_page: q.count, filters: q.filters }),
    signal: AbortSignal.timeout(RAIL_LIMITS.requestMs),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const data = await res.json();
  const hits: any[] = Array.isArray(data?.hits) ? data.hits.slice(0, q.count) : [];
  return src.index_id ? hits.map(h => slimIndexDoc(h.document ?? {}, ctx.card)) : hits.map(slimPipelineHit);
}

export function railCacheKey(ctx: RailContext, src: object, q: RailQuery): string {
  const card = src && 'index_id' in src ? ctx.card : null;          // pipeline cards come mapped
  return JSON.stringify([ctx.api, src, q.q, Object.entries(q.filters).sort(), q.count, card]);
}

function shopAllFor(ctx: RailContext, src: { index_id?: string; pipeline_id?: string }, q: RailQuery): string {
  const ss = ctx.searchSource ?? {};
  const same = (src.index_id && src.index_id === ss.index_id) || (src.pipeline_id && src.pipeline_id === ss.pipeline_id);
  if (!ctx.searchPath || !same) return '';
  return q.q ? `${ctx.searchPath}?q=${encodeURIComponent(q.q)}` : ctx.searchPath;
}

/** Results for every rail that finished in time, by section id. */
export async function loadRails(ctx: RailContext): Promise<Rails> {
  const out: Rails = {};
  const jobs = findRails(ctx.sections).map(async s => {
    const src = railSource(s, ctx.defaultSource);
    if (!src) { ctx.onError?.(s.id, 'no source'); return; }
    const q = railQuery(s);
    let failed = '';
    const items = await cache.get(railCacheKey(ctx, src, q), () =>
      search(ctx, src, q).catch(e => { failed = e?.name === 'TimeoutError' ? 'timed out' : String(e?.message ?? e); throw e; }));
    if (items === null) { ctx.onError?.(s.id, failed || 'failed'); return; }
    if (items.length) out[s.id] = { items, shopAll: shopAllFor(ctx, src, q) };
  });
  let timer: ReturnType<typeof setTimeout> | undefined;
  const budget = new Promise<'late'>(r => { timer = setTimeout(() => r('late'), RAIL_LIMITS.budgetMs); });
  const done = await Promise.race([Promise.all(jobs).then(() => 'done' as const), budget]);
  clearTimeout(timer);
  if (done === 'late') ctx.onError?.('*', `rail budget of ${RAIL_LIMITS.budgetMs} ms spent; slower rails left out`);
  return { ...out };
}
