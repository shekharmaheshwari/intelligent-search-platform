// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * What a page is built on, and what that means for the page: which search
 * provider runs it, which card fields it reads, and which features apply —
 * on a pipeline page, per tab.
 */
import type { CardConfig, ChatConfig, FeaturesConfig, PageConfig } from '../types.js';
import { defaultChat } from '../types.js';
import { IndexSearchProvider } from './IndexSearchProvider.js';
import { ALL_TAB, PIPELINE_CARD, PipelineSearchProvider } from './PipelineSearchProvider.js';
import type { SearchProvider } from './SearchProvider.js';

export const isPipelinePage = (cfg: Pick<PageConfig, 'pipeline_id'>) => !!cfg.pipeline_id;

/** A pipeline tab that searches one source (not All, not unknown). */
export const isSourceTab = (tab: string | null | undefined): tab is string => !!tab && tab !== ALL_TAB;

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

/**
 * Facet fields the sidebar shows on `tab`. An index page and the All tab use
 * the page's `facets`; a source tab uses its own list, or — when it has none —
 * every facet field that source has (`sourceFields`).
 */
export function facetsFor(cfg: PageConfig, tab: string | null, sourceFields: string[] = []): string[] {
  if (!isPipelinePage(cfg) || !isSourceTab(tab)) return cfg.facets;
  return cfg.tabs?.[tab]?.facets ?? sourceFields;
}

/** A source tab's chat settings, defaults filled in (disabled unless turned on). */
export function tabChat(cfg: PageConfig, tab: string): ChatConfig {
  return { ...defaultChat(), ...(cfg.tabs?.[tab]?.chat ?? {}) };
}

/**
 * The chat on `tab`, if any: which index answers and with what settings. Chat
 * answers from one index, so on a pipeline page only source tabs can have it.
 */
export function chatFor(cfg: PageConfig, tab: string | null): { indexId: string; chat: ChatConfig } | null {
  if (!isPipelinePage(cfg)) return cfg.chat?.enabled && cfg.index_id ? { indexId: cfg.index_id, chat: cfg.chat } : null;
  if (!isSourceTab(tab)) return null;
  const chat = tabChat(cfg, tab);
  return chat.enabled ? { indexId: tab, chat } : null;
}
