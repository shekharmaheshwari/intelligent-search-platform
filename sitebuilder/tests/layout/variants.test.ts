// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { layoutProblems } from '../../src/lib/layout/validate';
import { componentFor } from '../../src/components/sections/sectionComponents';
import { stockLevel } from '../../src/lib/helpers/itemHelper';
import { themeFonts, themeFontsHref, themeStyle } from '../../src/lib/helpers/themeHelper';
import { linksFrom, safeHref } from '../../src/lib/helpers/linkHelper';
import { defaultTheme } from '../../src/lib/types';
import { VARIANT_PAGES } from '../../e2e/fixtures/variants.mjs';

describe('variant fixtures', () => {
  for (const [id, cfg] of Object.entries(VARIANT_PAGES)) {
    it(`${id} is a valid layout (apart from the deliberately unsafe header link)`, () => {
      // The backend would refuse that link; the fixture keeps it to prove the renderer drops it too.
      const problems = layoutProblems((cfg as any).layout.sections, 'search');
      expect(problems.filter(p => !p.includes("'header'.content.links[3].url"))).toEqual([]);
    });
  }
});

describe('variant placement', () => {
  const s = (type: string, region: string, variant: string) =>
    ({ id: type, role: type, type, region, visible: true, content: {}, style: { variant, settings: {} } }) as any;
  const base = [s('results', 'main', 'grid')];
  it('top-bar and drawer filters go in main, sidebar in the aside', () => {
    expect(layoutProblems([...base, s('filters', 'main', 'top-bar')])).toEqual([]);
    expect(layoutProblems([...base, s('filters', 'aside', 'top-bar')]).join()).toContain('goes in main');
    expect(layoutProblems([...base, s('filters', 'aside', 'drawer')]).join()).toContain('goes in main');
    expect(layoutProblems([...base, s('filters', 'main', 'sidebar')]).join()).toContain('goes in aside');
  });
  it('variant components override the type component', () => {
    expect(componentFor('hero', 'media-right')).toBe(componentFor('hero', 'media-left'));
    expect(componentFor('hero', 'media-right')).not.toBe(componentFor('hero', 'centered'));
    expect(componentFor('filters', 'sidebar')).toBeDefined();
  });
});

describe('stockLevel', () => {
  it('reads in_stock and inventory counts', () => {
    expect(stockLevel({})).toBe('in');
    expect(stockLevel({ in_stock: false })).toBe('out');
    expect(stockLevel({ inventory_quantity: 3 })).toBe('low');
    expect(stockLevel({ inventory_quantity: 0 })).toBe('out');
    expect(stockLevel({ inventory_quantity: 40 })).toBe('in');
  });
});

describe('fonts', () => {
  it('falls back to the single font', () => {
    expect(themeFonts({ font: 'lora' })).toEqual({ heading: 'lora', body: 'lora' });
    expect(themeFonts({ font: 'lora', font_heading: 'oswald' })).toEqual({ heading: 'oswald', body: 'lora' });
    expect(themeFonts({ font: 'nope' as any, font_body: 'bogus' as any })).toEqual({ heading: 'inter', body: 'inter' });
  });
  it('loads every web font in one request', () => {
    const href = themeFontsHref({ font: 'system', font_heading: 'oswald', font_body: 'work_sans' })!;
    expect(href).toContain('family=Work+Sans');
    expect(href).toContain('family=Oswald');
    expect(themeFontsHref({ font: 'system' })).toBeNull();
  });
  it('defaults keep today\'s variables', () => {
    const css = themeStyle(defaultTheme(), '#6366f1');
    expect(css).toContain("--font-heading:'Inter'");
    expect(css).toContain('--badge-top:10px;--badge-left:10px;--badge-right:auto;--badge-bottom:auto');
    expect(css).toContain('--in-stock:#15803d');
  });
});

describe('links', () => {
  it('only safe targets become hrefs', () => {
    expect(safeHref('/plants')).toBe('/plants');
    expect(safeHref('https://x.example/a')).toBe('https://x.example/a');
    expect(safeHref('#visit')).toBe('#visit');
    for (const bad of ['javascript:alert(1)', '//evil.example', 'data:text/html,x', ' JaVaScRiPt:x', 42]) expect(safeHref(bad)).toBe('');
    expect(linksFrom([{ label: 'A', url: '/a' }, { label: '', url: '/b' }, 'x', { label: 'C', url: 'javascript:x' }]))
      .toEqual([{ label: 'A', url: '/a' }, { label: 'C', url: '' }]);
  });
});
