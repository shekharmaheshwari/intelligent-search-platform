// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { applyThemePackage, describeSummary } from '../../src/lib/themes/applyTheme';
import { exportThemePackage } from '../../src/lib/themes/exportTheme';
import { PRESETS } from '../../src/themes';
import { defaultPageConfig, type PageConfig } from '../../src/lib/types';
import { layoutFromLegacy } from '../../src/lib/layout/legacy';
import type { Section } from '../../src/lib/layout/schema';

const garden = PRESETS.find(p => p.name === 'Garden')!;

function legacyPage(): PageConfig {
  const c = defaultPageConfig();
  return { ...c, index_id: 'idx', facets: ['vendor'], logo_text: 'Fern Shop',
           theme: { ...c.theme, hero_title: 'Welcome to Fern Shop', logo_image: 'https://x.example/logo.png' } };
}
const find = (cfg: PageConfig, role: string) => cfg.layout!.sections.find(s => s.role === role);
const ok = (r: ReturnType<typeof applyThemePackage>) => { if (!r.ok) throw new Error(r.problems.join('; ')); return r; };

describe('applyThemePackage', () => {
  it('every preset applies to a default page', () => {
    for (const p of PRESETS) ok(applyThemePackage(legacyPage(), p));
  });

  it('keeps page content, takes theme style, adds sample sections as placeholders', () => {
    const { config, summary } = ok(applyThemePackage(legacyPage(), garden));
    expect(find(config, 'header')).toMatchObject({ content: { logo_text: 'Fern Shop' }, style: { variant: 'logo-center' }, placeholder: false });
    expect(find(config, 'hero')!.content.title).toBe('Welcome to Fern Shop');   // not the theme's sample title
    expect(find(config, 'hero')!.style.variant).toBe('media-right');
    expect(find(config, 'announcement')).toMatchObject({ placeholder: true });   // the page had none
    expect(find(config, 'filters')).toMatchObject({ region: 'main', style: { variant: 'top-bar' } });
    expect(summary.added).toEqual(['announcement']);
    expect(summary.restyled).toEqual(expect.arrayContaining(['header', 'hero', 'filters', 'results', 'footer']));
    expect(config.layout!.aside).toBe('hidden');
    expect(config.grid.desktop).toBe(5);
    expect(config.theme.font_heading).toBe('oswald');
    expect(config.theme.logo_image).toBe('https://x.example/logo.png');             // store look kept
    expect(config.theme_css?.source).toContain('isp-hero__title');
    expect(describeSummary(summary)).toMatch(/sections restyled, 1 added/);
  });

  it('never deletes what the user wrote', () => {
    const page = legacyPage();
    const banner: Section = { id: 'promo', role: 'promo', type: 'banner', region: 'lead', visible: true,
                              content: { text: 'Sale' }, style: { variant: 'text', settings: {} } } as Section;
    const empty: Section = { ...banner, id: 'blank', role: 'blank', content: {} };
    page.layout = { ...layoutFromLegacy(page), sections: [...layoutFromLegacy(page).sections, banner, empty] };
    const { config, summary } = ok(applyThemePackage(page, garden));
    expect(find(config, 'promo')).toMatchObject({ visible: false, content: { text: 'Sale' } });
    expect(find(config, 'blank')).toBeUndefined();
    expect(summary.hidden).toEqual(['promo']);
    expect(summary.removed).toContain('blank');
  });

  it('matches singletons by type when roles differ', () => {
    const page = legacyPage();
    const l = layoutFromLegacy(page);
    page.layout = { ...l, sections: l.sections.map(s => (s.type === 'header' ? { ...s, id: 'masthead', role: 'masthead' } : s)) };
    const { config } = ok(applyThemePackage(page, garden));
    const headers = config.layout!.sections.filter(s => s.type === 'header');
    expect(headers).toHaveLength(1);
    expect(headers[0].content.logo_text).toBe('Fern Shop');
  });

  it('keeps results and filters when the theme leaves them out', () => {
    const pkg = { ...garden, layouts: { search: { aside: 'left' as const, sections: [
      { role: 'results', type: 'results' as const, region: 'main' as const, style: { variant: 'grid', settings: {} } }] } } };
    const { config } = ok(applyThemePackage(legacyPage(), pkg));
    expect(find(config, 'filters')).toMatchObject({ region: 'aside', style: { variant: 'sidebar' } });
  });

  it('without a layout for the page kind, only the look changes', () => {
    const page = legacyPage();
    const { config, summary } = ok(applyThemePackage(page, { ...garden, layouts: {} }));
    expect(config.layout ?? null).toBeNull();
    expect(summary.layoutChanged).toBe(false);
    expect(config.theme.font_heading).toBe('oswald');
  });

  it('ignores store content in a package', () => {
    const { config } = ok(applyThemePackage(legacyPage(), { ...garden, theme: { ...garden.theme, logo_image: 'https://evil.example/x.png' } as any }));
    expect(config.theme.logo_image).toBe('https://x.example/logo.png');
  });
});

describe('exportThemePackage', () => {
  it('carries look and layout, never store content', () => {
    const applied = ok(applyThemePackage(legacyPage(), garden)).config;
    const pkg = exportThemePackage(applied, 'Mine');
    expect(pkg.theme).not.toHaveProperty('logo_image');
    expect(pkg.theme).not.toHaveProperty('hero_title');
    expect(pkg.layouts!.search!.sections.every(s => !('content' in s))).toBe(true);
    expect(pkg.grid).toEqual({ desktop: 5, tablet: 3, mobile: 2 });
    // and it round-trips
    ok(applyThemePackage(legacyPage(), pkg));
  });
});
