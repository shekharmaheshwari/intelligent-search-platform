// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * What a page is built on, and what that means for the page: which search
 * provider runs it, which card fields it reads, and which features apply.
 */
import type { CardConfig, FeaturesConfig, PageConfig } from '../types.js';
import { IndexSearchProvider } from './IndexSearchProvider.js';
import { PIPELINE_CARD, PipelineSearchProvider } from './PipelineSearchProvider.js';
import type { SearchProvider } from './SearchProvider.js';

export const isPipelinePage = (cfg: Pick<PageConfig, 'pipeline_id'>) => !!cfg.pipeline_id;

export function providerFor(cfg: Pick<PageConfig, 'index_id' | 'pipeline_id'>): SearchProvider | null {
  if (cfg.pipeline_id) return new PipelineSearchProvider(cfg.pipeline_id);
  if (cfg.index_id) return new IndexSearchProvider(cfg.index_id);
  return null;
}

/** Card fields: the page's own, or the pipeline's per-source mapping. */
export function effectiveCard(cfg: PageConfig): CardConfig {
  return isPipelinePage(cfg) ? { ...cfg.card, ...PIPELINE_CARD } : cfg.card;
}

/**
 * Features that need one index are off on pipeline pages: photo search, and
 * price bands (filtered on one price field, which sources name differently).
 */
export function effectiveFeatures(cfg: PageConfig): FeaturesConfig {
  return isPipelinePage(cfg) ? { ...cfg.features, image_search: false, price_filter: false } : cfg.features;
}

/** The chat assistant answers from one index, so it is off on pipeline pages. */
export function chatEnabled(cfg: PageConfig): boolean {
  return !!cfg.chat?.enabled && !isPipelinePage(cfg);
}
