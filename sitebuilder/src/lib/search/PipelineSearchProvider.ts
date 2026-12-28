// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * A page built on an ISP pipeline: one search over several indexes, with a tab
 * per source (and an "All" tab when the pipeline shows one).
 *
 * Sources name their fields differently, so each hit's card values come from
 * the pipeline's per-source card mapping (`_card`). They are copied onto the
 * document under the `PIPELINE_CARD` field names, which the page's card uses.
 */
import { fetchSuggestions } from '../repository/ispRepository.js';
import {
  fetchPipelinePublic, fetchSourcesAffinityDimensions, isPipelineImageSearchAvailable, searchPipeline,
  searchPipelineByImage, type PipelineHit, type PipelinePublic, type PipelineSearchResponse,
} from '../repository/pipelineRepository.js';
import type { CardConfig, FacetValue, Suggestion } from '../types.js';
import type { ImageQuery, ProviderQuery, ProviderResult, SearchProvider } from './SearchProvider.js';

export const ALL_TAB = 'all';
export const SOURCE_KEY = '__source';

/** Card field names a pipeline page reads (filled from each hit's `_card`). */
export const PIPELINE_CARD: Pick<CardConfig,
  'image_field' | 'title_field' | 'price_field' | 'subtitle_field' | 'badge_field' | 'url_field'> = {
  image_field: '__image', title_field: '__title', price_field: '__price',
  subtitle_field: '__subtitle', badge_field: '__badge', url_field: '__url',
};

const SUGGESTION_LIMIT = 8;

const CARD_ROLES = ['title', 'price', 'image', 'badge', 'url', 'subtitle'] as const;
const SEGMENT = /^([^[\]]+)((?:\[\d+\])*)$/;

/** Read a dot path with optional list indexes (`price.amount`, `images[0]`), as ISP does. */
export function resolvePath(doc: unknown, path: string): unknown {
  if (!path) return undefined;
  let cur: any = doc;
  for (const part of path.split('.')) {
    const m = SEGMENT.exec(part);
    if (!m || cur === null || typeof cur !== 'object' || Array.isArray(cur)) return undefined;
    cur = cur[m[1]];
    for (const idx of m[2].matchAll(/\[(\d+)\]/g)) {
      const i = Number(idx[1]);
      if (!Array.isArray(cur) || i >= cur.length) return undefined;
      cur = cur[i];
    }
  }
  return cur;
}

/** Card values for a source's raw document, like ISP's `_card` (unmapped roles use the same-named field). */
export function cardFor(doc: Record<string, any>, mapping: Record<string, string> = {}): Record<string, unknown> {
  return Object.fromEntries(CARD_ROLES.map(role => [role, resolvePath(doc, mapping[role] || role)]));
}

export function toDocument(hit: PipelineHit): Record<string, any> {
  const c = hit._card ?? {};
  return {
    ...hit.document,
    [SOURCE_KEY]: hit._source,
    __title: c.title, __price: c.price, __image: c.image,
    __subtitle: c.subtitle, __badge: c.badge, __url: c.url,
  };
}

export function toFacetRecord(list: PipelineSearchResponse['facet_counts'] | undefined): Record<string, FacetValue[]> {
  const out: Record<string, FacetValue[]> = {};
  for (const f of list ?? []) out[f.field_name] = f.counts;
  return out;
}

/** Merge per-source suggestions round-robin, dropping repeats (case-insensitive). */
export function mergeSuggestions(lists: Suggestion[][], limit = SUGGESTION_LIMIT): Suggestion[] {
  const out: Suggestion[] = [];
  const seen = new Set<string>();
  for (let i = 0; out.length < limit && lists.some(l => i < l.length); i++) {
    for (const l of lists) {
      const s = l[i];
      if (!s || seen.has(s.text.toLowerCase())) continue;
      seen.add(s.text.toLowerCase());
      out.push(s);
      if (out.length >= limit) break;
    }
  }
  return out;
}

function toResult(raw: PipelineSearchResponse): ProviderResult {
  return {
    docs: raw.hits.map(toDocument),
    found: raw.found,
    facetCounts: toFacetRecord(raw.facet_counts),
    tabs: raw.tabs,
    activeTab: raw.active_tab,
    maxPage: raw.max_page ?? null,
  };
}

export class PipelineSearchProvider implements SearchProvider {
  readonly kind = 'pipeline' as const;
  private info: Promise<PipelinePublic> | null = null;

  constructor(readonly pipelineId: string) {}

  private publicInfo(): Promise<PipelinePublic> {
    this.info ??= fetchPipelinePublic(this.pipelineId).catch(e => { this.info = null; throw e; });
    return this.info;
  }

  async search(q: ProviderQuery): Promise<ProviderResult> {
    const raw = await searchPipeline(this.pipelineId, {
      q: q.q || '*',
      mode: q.q ? q.mode : 'lexical',     // nothing to embed for a browse
      tab: q.tab, page: q.page, per_page: q.perPage, filters: q.filters,
      action_history: q.actionHistory?.length ? q.actionHistory : undefined,
    });
    return toResult(raw);
  }

  async searchByImage(q: ImageQuery): Promise<ProviderResult> {
    return toResult(await searchPipelineByImage(this.pipelineId, {
      image: q.image, q: q.q, tab: q.tab ?? null, page: q.page, per_page: q.perPage, filters: q.filters,
    }));
  }

  imageSearchAvailable() { return isPipelineImageSearchAvailable(this.pipelineId); }

  /**
   * Cards carry the sources' mapped prices (__price), so price sorting works.
   * The server-side price filter is a separate setting, off for pipelines (see effectiveFeatures).
   */
  async hasPrices(_field: string) { return true; }

  /** Facets of a browse over one tab (`null` = default; All gives the shared facets). */
  async baseFacets(tab: string | null): Promise<Record<string, FacetValue[]>> {
    const raw = await searchPipeline(this.pipelineId, {
      q: '*', mode: 'lexical', tab, page: 1, per_page: 1, filters: {},
    });
    return toFacetRecord(raw.facet_counts);
  }

  /** Typeahead from every source, merged. Best-effort: a failing source adds nothing. */
  async suggestions(q: string, sessionId: string): Promise<Suggestion[]> {
    const sources = (await this.publicInfo()).tabs.filter(t => t.key !== ALL_TAB).map(t => t.key);
    const lists = await Promise.all(sources.map(id => fetchSuggestions(id, q, sessionId).catch(() => [])));
    return mergeSuggestions(lists);
  }

  /** Each source's own dimensions; a view uses those of the item's source. */
  async affinityDimensions() {
    const sources = (await this.publicInfo()).tabs.filter(t => t.key !== ALL_TAB).map(t => t.key);
    return fetchSourcesAffinityDimensions(sources);
  }

  /** Raw documents from a source tab's index get that source's card mapping. */
  async cardMapper(tab: string | null): Promise<(doc: Record<string, any>) => Record<string, any>> {
    let mapping: Record<string, string> = {};
    try {
      mapping = (await this.publicInfo()).tabs.find(t => t.key === tab)?.card_mapping ?? {};
    } catch { /* fall back to same-named fields */ }
    const source = tab ?? '';
    return doc => toDocument({ document: doc, _source: source, _card: cardFor(doc, mapping) });
  }

  sourceOf(doc: Record<string, any>): string { return doc[SOURCE_KEY] ?? ''; }

  overviewIndex(activeTab: string | null): string {
    return activeTab && activeTab !== ALL_TAB ? activeTab : '';
  }
}
