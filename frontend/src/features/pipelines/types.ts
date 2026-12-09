// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

/** Wire types for /v1/pipelines (backend: isp/models/pipeline.py). */

export const ALL_TAB = 'all';
export const CARD_ROLES = ['title', 'price', 'image', 'badge', 'url', 'subtitle'] as const;
export type CardRole = typeof CARD_ROLES[number];

export type FieldFilter = Record<string, string[]>;

export interface PipelineSource {
  index_id: string;
  label: string;
  position: number;
  enabled: boolean;
  fixed_filter: FieldFilter;
  card_mapping: Partial<Record<CardRole, string>>;
}

export interface PipelineSettings {
  show_all_tab: boolean;
  default_tab: string;
  merge_strategy: string;
  source_timeout_s: number;
  max_concurrency: number;
  max_all_page: number;
}

export interface PipelineBody {
  name: string;
  slug: string;
  description: string;
  sources: PipelineSource[];
  settings: PipelineSettings;
}

export interface PipelineRecord extends PipelineBody {
  id: string;
  version: string;
}

export interface PipelineTab {
  key: string;
  label: string;
  found: number;
  error: string | null;
}

export interface PipelineHit {
  document: Record<string, unknown>;
  _source: string;
  _card: Partial<Record<CardRole, unknown>>;
}

export interface PipelineSearchResponse {
  active_tab: string;
  tabs: PipelineTab[];
  hits: PipelineHit[];
  found: number;
  page: number;
  facet_counts: Array<{ field_name: string; counts: Array<{ value: string; count: number }> }>;
}

export interface PipelineSearchRequest {
  q: string;
  tab?: string | null;
  page?: number;
  per_page?: number;
  filters?: FieldFilter;
}

export const DEFAULT_SETTINGS: PipelineSettings = {
  show_all_tab: true,
  default_tab: ALL_TAB,
  merge_strategy: 'rrf',
  source_timeout_s: 1.5,
  max_concurrency: 8,
  max_all_page: 10,
};
