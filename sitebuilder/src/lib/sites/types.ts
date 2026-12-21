// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Sites (docs/style.md §6.1), as `/v1/sites` returns them. */
import type { PageConfig, PageRecord, ThemeConfig } from '../types.js';
import type { Section } from '../layout/schema.js';
import type { CustomCss } from '../styles/customCss.js';

export type Source = { index_id: string; pipeline_id?: '' } | { pipeline_id: string; index_id?: '' };

export interface SiteConfig {
  name:           string;
  slug:           string;
  accent_color:   string;
  theme:          ThemeConfig;
  custom_css?:    CustomCss | null;
  theme_css?:     CustomCss | null;
  shared:         Section[];
  home_page_id:   string;
  search_page_id: string;
  default_source: Source | null;
}

export interface SiteRecord { id: string; slug: string; config: SiteConfig; url: string; created_at: string; updated_at: string }
export interface SitePageSummary { id: string; slug: string; kind: PageConfig['kind']; title: string }

/** `/v1/sites/{site}/home/public` and `/pages/{slug}/public`. */
export interface SitePagePublic {
  site:        SiteRecord;
  page:        PageRecord;
  search_path: string;
  /** The search page's source ({index_id} or {pipeline_id}); {} without one. */
  search_source?: Partial<Record<'index_id' | 'pipeline_id', string>>;
  cache_key:   string;
}
