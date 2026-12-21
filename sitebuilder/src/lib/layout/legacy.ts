// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Pages saved before layouts have four fixed blocks (nav, search, grid, footer)
 * and keep hero/announcement text in the theme. This maps them to sections so
 * they render exactly as before (docs/style.md §2, "Migrating existing pages").
 *
 * Blocks become regions: nav → top, search → lead, grid → aside + main,
 * footer → bottom. A legacy page that reordered blocks (e.g. search above nav)
 * now follows region order.
 */
import type { PageConfig } from '../types.js';
import type { PageLayout, Section } from './schema.js';

const style = (variant: string, settings: Record<string, unknown> = {}) => ({ variant, settings });

export function layoutFromLegacy(cfg: PageConfig): PageLayout {
  const t = cfg.theme;
  const shown = (type: string) => cfg.blocks.find(b => b.type === type)?.visible ?? false;
  const sections: Section[] = [];

  if (t.announcement.trim()) {
    sections.push({
      id: 'announcement', role: 'announcement', type: 'announcement', region: 'top', visible: true,
      content: { messages: [t.announcement] }, style: style('static'),
    });
  }
  sections.push({
    id: 'header', role: 'header', type: 'header', region: 'top', visible: shown('nav'),
    content: { logo_text: cfg.logo_text || cfg.page_title, logo_image: t.logo_image },
    style: style('logo-left', { show_logo: t.show_logo, show_logo_text: t.show_logo_text, search: t.nav_search ? 'box' : 'none' }),
  });
  sections.push({
    id: 'hero', role: 'hero', type: 'hero', region: 'lead', visible: shown('search'),
    content: { title: t.hero_title, subtitle: t.hero_subtitle, image: t.hero_image },
    style: style(t.hero_style === 'image' && t.hero_image ? 'background' : 'centered', { background: t.hero_style, search: true }),
  });
  sections.push({
    id: 'filters', role: 'filters', type: 'filters', region: 'aside', visible: shown('grid'),
    content: {}, style: style('sidebar'),
  });
  sections.push({
    id: 'results', role: 'results', type: 'results', region: 'main', visible: shown('grid'),
    content: {}, style: style('grid'),
  });
  sections.push({
    id: 'footer', role: 'footer', type: 'footer', region: 'bottom', visible: shown('footer'),
    content: { text: cfg.footer_text }, style: style('simple'),
  });
  return { aside: 'left', sections };
}

/** The page's layout: the saved one, or one derived from its legacy blocks. */
export function resolveLayout(cfg: PageConfig): PageLayout {
  return cfg.layout ?? layoutFromLegacy(cfg);
}
