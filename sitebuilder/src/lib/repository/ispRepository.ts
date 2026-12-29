// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
import type { ISPIndex, FieldConfig, CustomerAction, Suggestion, SearchMode, FacetValue, AffinityDimension } from '../types.js';

import { authHeaders, markUnauthorized } from '../auth.js';

const BASE = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';

/** Error from ISP carrying its HTTP status and `detail` message. */
export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function _fail(res: Response, label: string): Promise<never> {
  if (res.status === 401) markUnauthorized();
  let detail = '';
  try { const d = (await res.json()).detail; if (typeof d === 'string') detail = d; } catch { /* not JSON */ }
  throw new ApiError(res.status, detail || `ISP ${label} → HTTP ${res.status}`);
}

async function _get<T>(url: string): Promise<T> {
  const res = await fetch(url, { headers: authHeaders() });
  if (!res.ok) await _fail(res, `GET ${url}`);
  return res.json() as Promise<T>;
}

async function _post<T>(url: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body:    JSON.stringify(body),
    signal,
  });
  if (!res.ok) await _fail(res, `POST ${url}`);
  return res.json() as Promise<T>;
}

/** Read an SSE-over-POST body, calling `onEvent` for each `data:` JSON line. */
async function _readSse(res: Response, onEvent: (e: any) => void): Promise<void> {
  if (!res.body) return;
  const reader  = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = '';
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const lines = buf.split('\n');
    buf = lines.pop() ?? '';
    for (const line of lines) {
      if (!line.startsWith('data: ')) continue;
      const raw = line.slice(6).trim();
      if (!raw || raw === '[DONE]') continue;
      try { onEvent(JSON.parse(raw)); } catch { /* malformed event — skip */ }
    }
  }
}

export interface SearchHit {
  document:         Record<string, any>;
  text_match?:      number;
  /** Image search only: cosine distance to the shopper's photo (0 = identical). */
  vector_distance?: number;
}

export interface SearchResponse {
  hits:          SearchHit[];
  found:         number;
  page:          number;
  /** Query- and filter-scoped facet counts for this search. */
  facet_counts?: Record<string, FacetValue[]>;
}

export async function fetchIndexes(): Promise<ISPIndex[]> {
  const data = await _get<any>(`${BASE}/v1/indexes`);
  return Array.isArray(data) ? data : data.indexes ?? [];
}

export async function fetchIndexFields(indexId: string): Promise<FieldConfig[]> {
  const data = await _get<any>(`${BASE}/v1/indexes/${indexId}`);
  if (data.field_config?.length) return data.field_config;

  // Fallback: live Typesense schema for indexes without field_config
  const SKIP = new Set(['id','vec','metadata','chatContent','content','indexed_at','source_type',
                        'boost_queries_contains','boost_queries_equal','version_score']);
  const d2 = await _get<any>(`${BASE}/v1/indexes/${indexId}/fields`);
  return (d2.fields ?? [])
    .filter((f: any) => !f.system && !SKIP.has(f.name))
    .map((f: any) => ({ name: f.name, type: f.type, searchable: f.searchable ?? false, facet: f.facet ?? false }));
}

/**
 * The index's personalisation dimensions (empty when none are configured), from
 * the public endpoint so anonymous shoppers get them. ISP builds without it
 * (404) fall back to the index config, which needs a login.
 */
export async function fetchAffinityDimensions(indexId: string): Promise<AffinityDimension[]> {
  try {
    const data = await _get<any>(`${BASE}/v1/indexes/${indexId}/affinity-dimensions/public`);
    return Array.isArray(data.dimensions) ? data.dimensions : [];
  } catch (e) {
    if (!(e instanceof ApiError && e.status === 404)) throw e;
  }
  const data = await _get<any>(`${BASE}/v1/indexes/${indexId}`);
  return Array.isArray(data.affinity_dimensions) ? data.affinity_dimensions : [];
}

export interface SearchParams {
  q:              string;
  mode:           SearchMode;
  filters:        Record<string, string[]>;
  page:           number;
  perPage:        number;
  actionHistory?: CustomerAction[];
  pinnedHits?:    string[];
}

export async function searchIndexPublic(indexId: string, p: SearchParams): Promise<SearchResponse> {
  return _post(`${BASE}/v1/indexes/${indexId}/search/public`, {
    q:              p.q || '*',
    // An empty query has nothing to embed — lexical returns the browse order.
    mode:           p.q ? p.mode : 'lexical',
    page:           p.page,
    per_page:       p.perPage,
    filters:        p.filters,
    action_history: p.actionHistory?.length ? p.actionHistory : undefined,
    pinned_hits:    p.pinnedHits?.length ? p.pinnedHits : undefined,
  });
}

/** Products that look like the shopper's photo, optionally refined by text. */
export async function searchIndexByImage(
  indexId: string,
  p: { image: string; q: string; page: number; perPage: number; filters: Record<string, string[]> },
): Promise<SearchResponse> {
  return _post(`${BASE}/v1/indexes/${indexId}/search/image/public`, {
    image: p.image, q: p.q, page: p.page, per_page: p.perPage, filters: p.filters,
  });
}

/** Whether photo search is ready on this index (false on any error, incl. older ISP builds). */
export async function isImageSearchAvailable(indexId: string): Promise<boolean> {
  try {
    const res = await fetch(`${BASE}/v1/indexes/${indexId}/search/image/public`, { headers: authHeaders() });
    if (!res.ok) return false;
    return (await res.json()).enabled === true;
  } catch {
    return false;
  }
}

export async function fetchFacets(indexId: string): Promise<Record<string, FacetValue[]>> {
  const data = await _get<any>(`${BASE}/v1/indexes/${indexId}/facets`);
  return data.facets ?? {};
}

export async function fetchSuggestions(
  indexId: string, q: string, sessionId: string, limit = 8,
): Promise<Suggestion[]> {
  if (!q || q.length < 2) return [];
  const qs = new URLSearchParams({ q, index_id: indexId, session_id: sessionId, limit: String(limit) });
  const data = await _get<any>(`${BASE}/v1/suggest?${qs}`);
  return (data.suggestions ?? []).filter((s: any) => s && typeof s.text === 'string');
}

export interface OverviewSource { n: number; id: string; title: string; url: string }

export type OverviewEvent =
  | { type: 'skipped'; reason: string }
  | { type: 'sources'; sources: OverviewSource[] }
  | { type: 'text';    content: string }
  | { type: 'done';    cached: boolean }
  | { type: 'error';   content: string };

/**
 * Stream ISP's AI overview of the given top hits. Throws on a non-2xx
 * (409 = turned off in ISP Settings); abort via `signal` when a newer search starts.
 */
export async function streamSearchOverview(
  indexId: string,
  q:       string,
  docIds:  string[],
  onEvent: (e: OverviewEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(`${BASE}/v1/indexes/${indexId}/search/overview`, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body:    JSON.stringify({ q, doc_ids: docIds }),
    signal,
  });
  if (!res.ok || !res.body) throw new ApiError(res.status, `Overview → HTTP ${res.status}`);
  await _readSse(res, onEvent);
}

export type ChatEvent =
  | { type: 'text';     content: string }
  | { type: 'products'; products: any[] }
  | { type: 'error';    content: string };

/** Stream an ISP chat turn. `messages` may carry each turn's `products` for follow-up context. */
export async function streamChat(
  indexId:  string,
  query:    string,
  messages: { role: string; content: string; products?: any[] }[],
  onEvent:  (e: ChatEvent) => void,
): Promise<void> {
  const res = await fetch(`${BASE}/v1/indexes/${indexId}/chat`, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body:    JSON.stringify({ query, messages }),
  });
  if (!res.ok || !res.body) throw new ApiError(res.status, `Chat → HTTP ${res.status}`);
  await _readSse(res, onEvent);
}
