// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * A page as its site shows it: the site's look (theme, accent, theme and site
 * CSS) and shared sections, plus the page's own sections and CSS. Shared
 * sections the page hides are left out; the backend already checked the
 * composed page (services/infra/sites/checks.py).
 */
import type { PageConfig } from '../types.js';
import { REGION_ORDER } from '../layout/schema.js';
import type { SitePagePublic } from './types.js';

export function composeSitePage({ site, page }: Pick<SitePagePublic, 'site' | 'page'>): PageConfig {
  const s = site.config;
  const p = page.config;
  const hidden = new Set(p.hidden_shared ?? []);
  const shared = s.shared.filter(x => !hidden.has(x.role));
  const own = p.layout?.sections ?? [];
  const sections = [...shared, ...own].sort((a, b) => REGION_ORDER.indexOf(a.region!) - REGION_ORDER.indexOf(b.region!));
  return {
    ...p,
    accent_color: s.accent_color,
    theme:        { ...p.theme, ...s.theme },
    theme_css:    s.theme_css?.compiled ? s.theme_css : p.theme_css,
    site_css:     s.custom_css ?? null,
    layout:       { aside: p.layout?.aside ?? 'left', sections },
  };
}
