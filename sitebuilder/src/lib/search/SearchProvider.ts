// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * What the published page searches. The search controller only talks to this
 * interface, so a page can be built on one index or on a pipeline (several
 * indexes, a tab each) without the controller knowing which.
 */
import type { AffinityDimensionsBySource, CustomerAction, FacetValue, SearchMode, Suggestion } from '../types.js';

export interface SearchTab {
  key:   string;
  label: string;
  found: number;
  /** Set when that source failed or timed out; the other tabs still answer. */
  error: string | null;
}

export interface ProviderQuery {
  q:              string;
  mode:           SearchMode;
  filters:        Record<string, string[]>;
  page:           number;
  perPage:        number;
  /** Pipeline tab to show (`null` = the pipeline's default). Ignored by an index. */
  tab:            string | null;
  actionHistory?: CustomerAction[];
  pinnedHits?:    string[];
}

export interface ImageQuery {
  image: string; q: string; page: number; perPage: number; filters: Record<string, string[]>;
  /** Pipeline pages: the tab to search ('all' or a source); ignored by a single index. */
  tab?: string | null;
}

export interface ProviderResult {
  docs:         Record<string, any>[];
  found:        number;
  facetCounts?: Record<string, FacetValue[]>;
  /** Empty for a single index. */
  tabs:         SearchTab[];
  activeTab:    string | null;
  /** Deepest page this tab can serve (a pipeline's All tab is capped); null = no limit. */
  maxPage?:     number | null;
}

export interface SearchProvider {
  readonly kind: 'index' | 'pipeline';
  search(q: ProviderQuery): Promise<ProviderResult>;
  searchByImage(q: ImageQuery): Promise<ProviderResult>;
  imageSearchAvailable(): Promise<boolean>;
  /**
   * Whether results carry prices in `field` (false when the field doesn't exist).
   * Gates price sorting; the price filter also needs features.price_filter.
   */
  hasPrices(field: string): Promise<boolean>;
  /**
   * Facet values before any search (fills values a filtered search leaves out),
   * for a pipeline tab (`null` = the default tab). An index ignores the tab.
   */
  baseFacets(tab: string | null): Promise<Record<string, FacetValue[]>>;
  suggestions(q: string, sessionId: string): Promise<Suggestion[]>;
  /** Each source index's personalisation keys (by index id), or null to use the legacy ones. */
  affinityDimensions(): Promise<AffinityDimensionsBySource | null>;
  /** Index that holds `doc` (analytics are recorded per index). */
  sourceOf(doc: Record<string, any>): string;
  /**
   * Turns a raw document from `tab`'s index (e.g. a chat answer's products)
   * into what the page's cards read. Identity for an index page.
   */
  cardMapper(tab: string | null): Promise<(doc: Record<string, any>) => Record<string, any>>;
  /** Index the AI overview runs on for this tab; '' when it can't (several indexes). */
  overviewIndex(activeTab: string | null): string;
}
