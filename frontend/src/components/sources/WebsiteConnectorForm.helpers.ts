// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

// State and config building for WebsiteConnectorForm.svelte. The parent keeps
// the state (so it survives wizard step changes) and builds the config on save.

import type { SitemapConnectorConfig } from '../../lib/types';
import {
  initSitemapFromConnector, initIncludePatterns, initExcludePatterns, initMetaFields,
  buildSitemapConfig, type PatternRow, type MetaRow,
} from './SitemapConnectorTab.helpers';
import { initDiscovery, discoveryConfig, validateDiscoveryUrl, type DiscoveryMode } from './WebsiteDiscoveryFields.helpers';

export interface WebsiteFormState {
  discovery:       DiscoveryMode;
  maxDepth:        number;
  url:             string;
  maxPages:        number;
  selector:        string;
  userAgent:       string;
  pagesPerWorker:  number;
  maxWorkers:      number;
  includePatterns: PatternRow[];
  excludePatterns: PatternRow[];
  metaFields:      MetaRow[];
}

/** Form state from a saved connector (or an empty one for a new index). */
export function initWebsiteForm(connector: Record<string, unknown> = {}): WebsiteFormState {
  return {
    ...initDiscovery(connector),
    ...initSitemapFromConnector(connector),
    includePatterns: initIncludePatterns(connector),
    excludePatterns: initExcludePatterns(connector),
    metaFields:      initMetaFields(connector),
  };
}

/** Error message for the form, or '' when it can be saved. */
export function validateWebsiteForm(s: WebsiteFormState): string {
  return validateDiscoveryUrl(s.discovery, s.url);
}

/** The connector config to send to the API. */
export function buildWebsiteConfig(s: WebsiteFormState): SitemapConnectorConfig {
  return {
    ...buildSitemapConfig(s, s.includePatterns, s.excludePatterns, s.metaFields),
    ...discoveryConfig(s.discovery, s.maxDepth),
  };
}
