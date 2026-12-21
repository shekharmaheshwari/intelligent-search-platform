// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** The page's look and layout as a theme package — never its logo, photos or copy (§5). */
import type { PageConfig } from '../types.js';
import { withDefaults } from '../types.js';
import { layoutFromLegacy } from '../layout/legacy.js';
import { STORE_KEYS, THEME_FORMAT, type ThemePackage } from './package.js';

export function exportThemePackage(cfgIn: PageConfig, name: string, description = ''): ThemePackage {
  const cfg = withDefaults(cfgIn);
  const layout = cfg.layout ?? layoutFromLegacy(cfg);
  const theme = Object.fromEntries(Object.entries(cfg.theme).filter(([k]) => !(STORE_KEYS as readonly string[]).includes(k)));
  // Theme CSS first, then the page's own: both travel with the look.
  const css = [cfg.theme_css?.source, cfg.custom_css?.source].filter(s => s?.trim()).join('\n\n');
  const lang = cfg.theme_css?.lang === 'scss' || cfg.custom_css?.lang === 'scss' ? 'scss' : 'css';
  return {
    format: THEME_FORMAT,
    name: name.trim() || 'Untitled theme',
    description,
    accent_color: cfg.accent_color,
    theme,
    grid: { desktop: cfg.grid.desktop, tablet: cfg.grid.tablet, mobile: cfg.grid.mobile },
    layouts: {
      search: {
        aside: layout.aside,
        sections: layout.sections.map(({ id, role, type, region, visible, style }) => ({ id, role, type, region, visible, style })),
      },
    },
    custom_css: css ? { lang, source: css, compiled: '', hash: '' } : null,
  };
}
