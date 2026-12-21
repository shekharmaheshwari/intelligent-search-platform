// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, beforeEach } from 'vitest';
import { get } from 'svelte/store';
import { composeSitePage } from '../../src/lib/sites/compose';
import { SITE, SITE_PAGES } from '../../e2e/fixtures/sites.mjs';
import { layoutProblems } from '../../src/lib/layout/validate';
import { config } from '../../src/lib/stores/builderStore';
import { defaultPageConfig, type PageRecord } from '../../src/lib/types';
import { setPageKind, setPageSite, sites, toggleHiddenShared } from '../../src/lib/controller/pageSiteController';
import { blankSite, copyLookFrom, siteDraft, takeSharedFrom } from '../../src/lib/controller/siteController';

describe('composeSitePage', () => {
  it('adds shared sections in region order and takes the site look', () => {
    const cfg = composeSitePage({ site: SITE as any, page: SITE_PAGES.home as any });
    expect(cfg.layout!.sections.map(s => s.id)).toEqual(['announcement', 'header', 'hero', 'footer']);
    expect(cfg.accent_color).toBe('#2f6b3a');
    expect(cfg.theme.background).toBe('#f6f3ec');
    expect(cfg.site_css?.compiled).toContain('isp-header__logo');
    expect(layoutProblems(cfg.layout!.sections, 'content')).toEqual([]);
  });
  it('leaves out shared sections the page hides', () => {
    const cfg = composeSitePage({ site: SITE as any, page: SITE_PAGES.about as any });
    expect(cfg.layout!.sections.map(s => s.id)).not.toContain('announcement');
  });
  it('every fixture page composes into a valid page', () => {
    for (const p of Object.values(SITE_PAGES) as any[]) {
      const cfg = composeSitePage({ site: SITE as any, page: p });
      expect(layoutProblems(cfg.layout!.sections, p.config.kind)).toEqual([]);
    }
  });
});

describe('page kind and site', () => {
  beforeEach(() => {
    config.set({ ...defaultPageConfig(), index_id: 'idx' });
    sites.set([SITE as any]);
  });

  it('joining a site drops the section types it shares', () => {
    setPageSite('site-1');
    const types = get(config).layout!.sections.map(s => s.type);
    expect(types).not.toContain('header');
    expect(types).toContain('results');
    expect(get(config).site_id).toBe('site-1');
  });

  it('a content page has no source or results', () => {
    setPageKind('content');
    const c = get(config);
    expect([c.kind, c.index_id, c.pipeline_id]).toEqual(['content', '', '']);
    expect(c.layout!.sections.some(s => s.type === 'results' || s.type === 'filters')).toBe(false);
    expect(layoutProblems(c.layout!.sections, 'content')).toEqual([]);
  });

  it('a search page in a site keeps its own layout', () => {
    setPageSite('site-1');
    setPageKind('content');
    setPageKind('search');
    const c = get(config);
    expect(c.layout).not.toBeNull();
    expect(c.layout!.sections.some(s => s.type === 'results')).toBe(true);
    expect(c.layout!.sections.some(s => s.type === 'header')).toBe(false);
  });

  it('hides and shows shared sections', () => {
    toggleHiddenShared('announcement', true);
    expect(get(config).hidden_shared).toEqual(['announcement']);
    toggleHiddenShared('announcement', false);
    expect(get(config).hidden_shared).toEqual([]);
  });
});

describe('site console', () => {
  it('copies a page look and takes its shared sections', () => {
    siteDraft.set(blankSite());
    const page = { id: 'p', slug: 'p', url: '', created_at: '', updated_at: '',
                   config: { ...defaultPageConfig(), index_id: 'i', accent_color: '#123456', logo_text: 'Shop' } } as PageRecord;
    copyLookFrom(page);
    takeSharedFrom(page);
    const d = get(siteDraft)!;
    expect(d.accent_color).toBe('#123456');
    expect(d.shared.map(s => s.type)).toEqual(['header', 'footer']);
    expect(d.shared[0].content.logo_text).toBe('Shop');
  });
});

describe('content page fixture', () => {
  it('is a valid content layout', async () => {
    const { VISIT_SECTIONS } = await import('../../e2e/fixtures/sites.mjs');
    const { layoutProblems } = await import('../../src/lib/layout/validate');
    expect(layoutProblems(VISIT_SECTIONS as any, 'content')).toEqual([]);
  });
});

describe('site theme', () => {
  it('a package becomes the site look, keeping the logo', async () => {
    const { siteLookFrom } = await import('../../src/lib/sites/siteTheme');
    const { PRESETS } = await import('../../src/themes/index');
    const { defaultTheme } = await import('../../src/lib/types');
    const site = { name: 'S', slug: 's', accent_color: '#111111', theme: { ...defaultTheme(), logo_image: 'https://l.test/a.png' },
                   shared: [], home_page_id: '', search_page_id: '', default_source: null } as any;
    const garden = PRESETS.find(p => p.name.toLowerCase().includes('garden'))!;
    const look = siteLookFrom(garden, site);
    expect(look.theme.logo_image).toBe('https://l.test/a.png');
    expect(look.accent_color).toBe(garden.accent_color || '#111111');
    expect(look.theme.background).toBe({ ...defaultTheme(), ...garden.theme }.background);
    if (garden.custom_css?.source) expect(look.theme_css).toMatchObject({ source: garden.custom_css.source, compiled: '' });
  });

  it('recognises the theme a site already has, whatever its logo', async () => {
    const { hasLookOf, siteLookFrom } = await import('../../src/lib/sites/siteTheme');
    const { PRESETS } = await import('../../src/themes/index');
    const { defaultTheme } = await import('../../src/lib/types');
    const site = { name: 'S', slug: 's', accent_color: '#111111', theme: defaultTheme(),
                   shared: [], home_page_id: '', search_page_id: '', default_source: null } as any;
    for (const pkg of PRESETS) {
      const themed = { ...site, ...siteLookFrom(pkg, site) };
      themed.theme = { ...themed.theme, logo_image: 'https://l.test/b.png' };
      expect(PRESETS.filter(p => hasLookOf(p, themed)).map(p => p.name)).toEqual([pkg.name]);
      expect(hasLookOf(pkg, { ...themed, theme: { ...themed.theme, background: '#123456' } })).toBe(false);
    }
  });
});

describe('page address', () => {
  it('is inside the site when the page belongs to one', async () => {
    const { pageUrl } = await import('../../src/lib/sites/pageUrl');
    const sites = [{ id: 's1', slug: 'garden', url: 'http://x/s/garden', config: { home_page_id: 'p1' } }] as any;
    const page = (id: string, config: object) => ({ id, url: `http://x/p/${id}`, config }) as any;
    expect(pageUrl(page('p1', { site_id: 's1', slug: 'home' }), sites)).toBe('http://x/s/garden');
    expect(pageUrl(page('p2', { site_id: 's1', slug: 'visit' }), sites)).toBe('http://x/s/garden/visit');
    expect(pageUrl(page('p3', { site_id: 's1', slug: '' }), sites)).toBe('http://x/s/garden/p3');
    expect(pageUrl(page('p4', { site_id: '', slug: 'a' }), sites)).toBe('http://x/p/p4');
    expect(pageUrl(page('p5', { site_id: 'gone', slug: 'a' }), sites)).toBe('http://x/p/p5');
  });
});
