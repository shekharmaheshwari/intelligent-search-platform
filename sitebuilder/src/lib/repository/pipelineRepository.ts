// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * ISP pipelines (`/v1/pipelines`): one search over several indexes, a tab each.
 * Listing needs the ISP login (builder); search and the tab list are public.
 */
import type { AffinityDimensionsBySource, CustomerAction, FacetValue, ISPPipeline, SearchMode } from '../types.js';
import { authHeaders, markUnauthorized } from '../auth.js';
import { ApiError, fetchAffinityDimensions } from './ispRepository.js';

const BASE = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';
const enc = encodeURIComponent;

async function _request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: { ...(body ? { 'Content-Type': 'application/json' } : {}), ...authHeaders() },
    body:    body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    if (res.status === 401) markUnauthorized();
    let detail = '';
    try { const d = (await res.json()).detail; if (typeof d === 'string') detail = d; } catch { /* not JSON */ }
    throw new ApiError(res.status, detail || `Pipeline ${method} ${path} → HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export interface PipelineTab { key: string; label: string; found: number; error: string | null }

export interface PipelineHit {
  document: Record<string, any>;
  /** Index id of the source this hit came from. */
  _source:  string;
  /** Card values mapped per source in ISP (title, price, image, badge, url, subtitle). */
  _card:    Record<string, unknown>;
}

export interface PipelineSearchResponse {
  active_tab:   string;
  tabs:         PipelineTab[];
  hits:         PipelineHit[];
  found:        number;
  page:         number;
  facet_counts: { field_name: string; counts: FacetValue[] }[];
  /** Deepest page this tab serves at this page size; null = no limit. */
  max_page?:    number | null;
}

export interface PipelinePublic {
  id: string; slug: string; name: string; description: string;
  /** Source tabs carry their card mapping (card role → field path); All has none. */
  tabs: { key: string; label: string; card_mapping?: Record<string, string> }[];
  default_tab: string;
}

export function fetchPipelines(): Promise<ISPPipeline[]> {
  return _request('GET', '/v1/pipelines');
}

export function fetchPipelinePublic(ref: string): Promise<PipelinePublic> {
  return _request('GET', `/v1/pipelines/${enc(ref)}/public`);
}

export function searchPipeline(ref: string, body: {
  q: string; tab: string | null; page: number; per_page: number; mode: SearchMode; filters: Record<string, string[]>;
  action_history?: CustomerAction[];
}): Promise<PipelineSearchResponse> {
  return _request('POST', `/v1/pipelines/${enc(ref)}/search/public`, body);
}

/** Products that look like the photo, from every source with indexed product images. */
export function searchPipelineByImage(ref: string, body: {
  image: string; q: string; tab: string | null; page: number; per_page: number; filters: Record<string, string[]>;
}): Promise<PipelineSearchResponse> {
  return _request('POST', `/v1/pipelines/${enc(ref)}/search/image/public`, body);
}

/** Whether any source of the pipeline can search by photo (false on any error, incl. older ISP builds). */
export async function isPipelineImageSearchAvailable(ref: string): Promise<boolean> {
  try {
    const res = await fetch(`${BASE}/v1/pipelines/${enc(ref)}/search/image/public`, { headers: authHeaders() });
    if (!res.ok) return false;
    return (await res.json()).enabled === true;
  } catch {
    return false;
  }
}

/**
 * Each source's own personalisation dimensions, by index id, so a view is
 * recorded with the settings (e.g. price_tier thresholds) of the source the
 * item came from. A source whose settings can't be read is left out.
 */
export async function fetchSourcesAffinityDimensions(indexIds: string[]): Promise<AffinityDimensionsBySource> {
  const lists = await Promise.allSettled(indexIds.map(id => fetchAffinityDimensions(id)));
  const out: AffinityDimensionsBySource = {};
  lists.forEach((r, i) => { if (r.status === 'fulfilled') out[indexIds[i]] = r.value; });
  return out;
}
