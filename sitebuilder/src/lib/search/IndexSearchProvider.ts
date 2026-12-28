// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** A page built on one index: the ISP index search API, unchanged. */
import {
  fetchAffinityDimensions, fetchFacets, fetchSuggestions, isImageSearchAvailable,
  searchIndexByImage, searchIndexPublic, type SearchResponse,
} from '../repository/ispRepository.js';
import { PRICE_ANY } from '../stores/searchStore.js';
import type { ImageQuery, ProviderQuery, ProviderResult, SearchProvider } from './SearchProvider.js';

function toResult(raw: SearchResponse): ProviderResult {
  return {
    docs: raw.hits.map(h => h.document), found: raw.found, facetCounts: raw.facet_counts,
    tabs: [], activeTab: null,
  };
}

export class IndexSearchProvider implements SearchProvider {
  readonly kind = 'index' as const;

  constructor(readonly indexId: string) {}

  async search(q: ProviderQuery): Promise<ProviderResult> {
    return toResult(await searchIndexPublic(this.indexId, {
      q: q.q, mode: q.mode, filters: q.filters, page: q.page, perPage: q.perPage,
      actionHistory: q.actionHistory, pinnedHits: q.pinnedHits,
    }));
  }

  async searchByImage(q: ImageQuery): Promise<ProviderResult> {
    return toResult(await searchIndexByImage(this.indexId, q));
  }

  imageSearchAvailable() { return isImageSearchAvailable(this.indexId); }

  /**
   * One counting search: documents whose `field` is a number of 0 or more.
   * ISP rejects a filter on a field the index doesn't have, which also means no prices.
   */
  async hasPrices(field: string): Promise<boolean> {
    try {
      const raw = await searchIndexPublic(this.indexId, {
        q: '', mode: 'lexical', filters: { [field]: [PRICE_ANY] }, page: 1, perPage: 1,
      });
      return raw.found > 0;
    } catch {
      return false;
    }
  }
  baseFacets(_tab?: string | null) { return fetchFacets(this.indexId); }
  suggestions(q: string, sessionId: string) { return fetchSuggestions(this.indexId, q, sessionId); }
  async affinityDimensions() { return { [this.indexId]: await fetchAffinityDimensions(this.indexId) }; }
  async cardMapper(_tab?: string | null) { return (doc: Record<string, any>) => doc; }
  sourceOf()            { return this.indexId; }
  overviewIndex()       { return this.indexId; }
}
