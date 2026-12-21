// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Theme package (docs/style.md §5): look and layout only. Checked by the backend on import and save. */
import type { AsidePosition, PageKind, Section } from '../layout/schema.js';
import type { GridConfig, ThemeConfig } from '../types.js';
import type { CustomCss } from '../styles/customCss.js';

export const THEME_FORMAT = 1;

/** Store-specific values a theme never carries. */
export const STORE_KEYS = ['logo_image', 'logo_height', 'announcement', 'hero_title', 'hero_subtitle', 'hero_image'] as const;

export type PackageSection = Omit<Section, 'id' | 'visible' | 'content'> & Partial<Pick<Section, 'id' | 'visible' | 'content'>>;

export interface ThemePackage {
  format:        number;
  name:          string;
  description?:  string;
  accent_color?: string;
  theme:         Partial<ThemeConfig>;
  grid?:         Partial<Pick<GridConfig, 'desktop' | 'tablet' | 'mobile'>>;
  layouts?:      Partial<Record<PageKind, { aside: AsidePosition; sections: PackageSection[] }>>;
  custom_css?:   CustomCss | null;
}
