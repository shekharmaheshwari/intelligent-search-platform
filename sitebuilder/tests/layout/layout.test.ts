// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { layoutProblems, canAdd } from '../../src/lib/layout/validate';
import { layoutFromLegacy, resolveLayout } from '../../src/lib/layout/legacy';
import { LAYOUT_RULES, type Section } from '../../src/lib/layout/schema';
import { defaultPageConfig } from '../../src/lib/types';

const sec = (type: Section['type'], region: Section['region'], extra: Partial<Section> = {}): Section => ({
  id: extra.id ?? type, role: extra.role ?? extra.id ?? type, type, region, visible: true,
  content: {}, style: { variant: LAYOUT_RULES.types[type].variants[0], settings: {} }, ...extra,
});

const searchPage = (...extra: Section[]) => [
  sec('header', 'top'), sec('hero', 'lead'), sec('filters', 'aside'), sec('results', 'main'), sec('footer', 'bottom'), ...extra,
];

describe('layoutProblems', () => {
  it('accepts a standard search page', () => {
    expect(layoutProblems(searchPage())).toEqual([]);
  });

  it('needs exactly one results section on a search page, none on a content page', () => {
    expect(layoutProblems([sec('header', 'top')])).toContain("a search page needs a 'results' section");
    expect(layoutProblems([sec('results', 'main')], 'content').join()).toContain("content page can't have a 'results'");
  });

  it('applies singleton limits to site-shared plus page sections', () => {
    const shared = [sec('header', 'top', { id: 'site-header', role: 'site-header' })];
    expect(layoutProblems(searchPage(), 'search', shared).join()).toContain("at most 1 'header'");
  });

  it('checks regions, variants, fields and URLs', () => {
    expect(layoutProblems(searchPage(sec('banner', 'aside', { id: 'b' }))).join()).toContain("can't be in region 'aside'");
    expect(layoutProblems(searchPage(sec('banner', 'tail', { id: 'b', style: { variant: 'huge', settings: {} } }))).join()).toContain('unknown variant');
    expect(layoutProblems(searchPage(sec('banner', 'tail', { id: 'b', content: { onclick: 'x' } }))).join()).toContain("'onclick' is not a content field");
    expect(layoutProblems(searchPage(sec('banner', 'tail', { id: 'b', content: { link: 'javascript:alert(1)' } }))).join()).toContain('not an allowed link');
  });

  it('defines columns.children: 2–4 columns, no nesting, no results inside', () => {
    const cols = (children: Section[][]) => sec('columns', 'tail', { children });
    expect(layoutProblems(searchPage(cols([[sec('banner', undefined, { id: 'a' })], [sec('image-text', undefined, { id: 'b' })]])))).toEqual([]);
    expect(layoutProblems(searchPage(cols([[]]))).join()).toContain('2–4 columns');
    expect(layoutProblems(searchPage(cols([[sec('results', undefined, { id: 'r2' })], []]))).join()).toContain("'results' can't be placed inside columns");
  });
});

describe('canAdd', () => {
  it('respects region and per-page limits', () => {
    expect(canAdd(searchPage(), 'header', 'top')).toBe(false);
    expect(canAdd(searchPage(), 'banner', 'tail')).toBe(true);
    expect(canAdd(searchPage(), 'banner', 'aside')).toBe(false);
    expect(canAdd(searchPage(), 'results', 'main', 'content')).toBe(false);
  });
});

describe('legacy pages', () => {
  it('map blocks and theme text to valid sections', () => {
    const cfg = defaultPageConfig();
    cfg.index_id = 'i1';
    cfg.theme.announcement = 'Free pickup';
    cfg.theme.hero_title = 'Find it';
    cfg.footer_text = 'Bye';
    const layout = layoutFromLegacy(cfg);
    expect(layoutProblems(layout.sections)).toEqual([]);
    expect(layout.sections.map(s => `${s.region}:${s.type}`)).toEqual([
      'top:announcement', 'top:header', 'lead:hero', 'aside:filters', 'main:results', 'bottom:footer',
    ]);
    expect(layout.sections.find(s => s.type === 'hero')!.content.title).toBe('Find it');
    expect(layout.sections.find(s => s.type === 'footer')!.content.text).toBe('Bye');
  });

  it('keep hidden blocks hidden and use an image hero only with an image', () => {
    const cfg = defaultPageConfig();
    cfg.blocks = cfg.blocks.map(b => b.type === 'nav' ? { ...b, visible: false } : b);
    cfg.theme.hero_style = 'image';
    const layout = layoutFromLegacy(cfg);
    expect(layout.sections.find(s => s.type === 'header')!.visible).toBe(false);
    expect(layout.sections.find(s => s.type === 'hero')!.style.variant).toBe('centered');
    cfg.theme.hero_image = 'https://example.com/a.jpg';
    expect(layoutFromLegacy(cfg).sections.find(s => s.type === 'hero')!.style.variant).toBe('background');
  });

  it('a saved layout wins over the legacy blocks', () => {
    const cfg = { ...defaultPageConfig(), layout: { aside: 'right' as const, sections: searchPage() } };
    expect(resolveLayout(cfg).aside).toBe('right');
  });
});
