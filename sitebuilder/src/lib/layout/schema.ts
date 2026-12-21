// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Page layout: sections placed in regions (docs/style.md §2). Mirrors the
 * backend's isp/models/page_layout.py; the rules live in rules.json.
 */
import RULES from './rules.json' with { type: 'json' };

export type Region   = 'top' | 'lead' | 'aside' | 'main' | 'tail' | 'bottom';
export type PageKind = 'search' | 'content';
export type AsidePosition = 'left' | 'right' | 'hidden';

export type SectionType =
  | 'announcement' | 'header' | 'hero' | 'banner' | 'info-strip' | 'feature-cards'
  | 'link-cards' | 'image-text' | 'event-list' | 'content' | 'spacer' | 'product-rail'
  | 'newsletter' | 'filters' | 'results' | 'footer' | 'columns';

export interface SectionStyle {
  variant:  string;
  /** Presentation only: columns, alignment, image ratio, size… (theme-owned). */
  settings: Record<string, unknown>;
}

export interface Section {
  /** Unique within the page; rendered as data-section. */
  id:       string;
  /** Stable slot name themes match on, unique within the page ("hero", "promo-1"). */
  role:     string;
  type:     SectionType;
  /** Absent only inside a columns container. */
  region?:  Region;
  visible:  boolean;
  /** Page-owned: text, images, links, items, queries. A theme never replaces it. */
  content:  Record<string, unknown>;
  style:    SectionStyle;
  /** Sample content from a theme package: drawn in the builder preview only, until edited. */
  placeholder?: boolean;
  /** `columns` only: one stack of sections per column. */
  children?: Section[][];
}

export interface PageLayout {
  aside:    AsidePosition;
  sections: Section[];
}

export interface TypeRules {
  regions:     Region[];
  max:         number | null;
  min_search?: number;
  kinds:       PageKind[];
  variants:    string[];
  /** Regions a variant is limited to, when narrower than `regions`. */
  variant_regions?: Record<string, Region[]>;
  content:     string[];
  style:       string[];
  requires?:   SectionType;
  container?:  boolean;
}

export const LAYOUT_RULES = RULES as unknown as {
  version:          number;
  regions:          Region[];
  page_kinds:       PageKind[];
  aside_positions:  AsidePosition[];
  limits:           { sections: number; columns_min: number; columns_max: number; string: number; markdown: number; list: number; depth: number; id: number };
  structural_roles: string[];
  types:            Record<SectionType, TypeRules>;
  not_in_columns:   SectionType[];
  url_keys:         string[];
};

export const REGION_ORDER: Region[] = LAYOUT_RULES.regions;
