// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** A page built on one index: the ISP index search API, unchanged. */
import {
  fetchAffinityDimensions, fetchFacets, fetchSuggestions, isImageSearchAvailable,
  searchIndexByImage, searchIndexPublic, type SearchResponse,
} from '../repository/ispRepository.js';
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
  baseFacets(_tab?: string | null) { return fetchFacets(this.indexId); }
  suggestions(q: string, sessionId: string) { return fetchSuggestions(this.indexId, q, sessionId); }
  affinityDimensions()  { return fetchAffinityDimensions(this.indexId); }
  async cardMapper(_tab?: string | null) { return (doc: Record<string, any>) => doc; }
  sourceOf()            { return this.indexId; }
  overviewIndex()       { return this.indexId; }
}
