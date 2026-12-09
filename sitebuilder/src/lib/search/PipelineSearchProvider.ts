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
  fetchPipelinePublic, searchPipeline, type PipelineHit, type PipelinePublic, type PipelineSearchResponse,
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
    });
    return {
      docs: raw.hits.map(toDocument),
      found: raw.found,
      facetCounts: toFacetRecord(raw.facet_counts),
      tabs: raw.tabs,
      activeTab: raw.active_tab,
      maxPage: raw.max_page ?? null,
    };
  }

  async searchByImage(_q: ImageQuery): Promise<ProviderResult> {
    throw new Error('Photo search is not available on pipeline pages');
  }

  async imageSearchAvailable() { return false; }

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

  async affinityDimensions() { return null; }

  sourceOf(doc: Record<string, any>): string { return doc[SOURCE_KEY] ?? ''; }

  overviewIndex(activeTab: string | null): string {
    return activeTab && activeTab !== ALL_TAB ? activeTab : '';
  }
}
