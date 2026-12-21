// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { get } from 'svelte/store';
import { PAGE_TEMPLATES, templateSections } from '../../src/lib/templates/pageTemplates';
import { layoutProblems } from '../../src/lib/layout/validate';
import { applyTemplate } from '../../src/lib/controller/templateController';
import { config } from '../../src/lib/stores/builderStore';
import { defaultPageConfig } from '../../src/lib/types';

vi.mock('../../src/lib/repository/sitesRepository', () => ({
  createSite: vi.fn(async (cfg: any) => ({ id: 'site-9', slug: cfg.slug, config: cfg, url: '', created_at: '', updated_at: '' })),
  updateSite: vi.fn(async (id: string, cfg: any) => ({ id, slug: cfg.slug, config: cfg, url: '', created_at: '', updated_at: '' })),
}));
vi.mock('../../src/lib/repository/pagesRepository', () => ({
  createPage: vi.fn(async (cfg: any) => ({ id: 'page-1', slug: cfg.slug, config: cfg, index_id: '', pipeline_id: '', url: '', created_at: '', updated_at: '' })),
}));

describe('page templates', () => {
  for (const t of PAGE_TEMPLATES) {
    it(`${t.id} is a valid content layout, in a site and stand-alone`, () => {
      expect(layoutProblems(templateSections(t.id, true), 'content')).toEqual([]);
      expect(layoutProblems(templateSections(t.id, false), 'content')).toEqual([]);
    });
  }
  it('pages in a site leave shared sections to the site; stand-alone pages drop source-less rails', () => {
    const types = (inSite: boolean) => templateSections('home', inSite).map(s => s.type);
    expect(types(true)).not.toContain('header');
    expect(types(true)).toContain('product-rail');
    expect(types(false)).toContain('header');
    expect(types(false)).not.toContain('product-rail');
  });
  it('sample text is a placeholder; ids are unique; children have no region', () => {
    const all = templateSections('about', false);
    expect(all.find(s => s.id === 'story')!.placeholder).toBe(true);
    const cols = all.find(s => s.type === 'columns')!;
    expect(cols.children!.flat().every(c => c.region === undefined)).toBe(true);
    const ids = [...all, ...cols.children!.flat()].map(s => s.id);
    expect(new Set(ids).size).toBe(ids.length);
  });
  it('applying one makes a content page with the template layout', () => {
    config.set({ ...defaultPageConfig(), index_id: 'idx', layout: null });
    expect(applyTemplate('landing')).toBe(true);
    const c = get(config);
    expect(c.kind).toBe('content');
    expect(c.index_id).toBe('');
    expect(c.layout!.sections.map(s => s.id)).toContain('hero');
  });
});

describe('Home starter', () => {
  beforeEach(() => vi.clearAllMocks());
  it('creates the site, a home page in it, then links them', async () => {
    const { createHomeStarter, starterHomeSections, starterShared } = await import('../../src/lib/sites/homeStarter');
    const sites = await import('../../src/lib/repository/sitesRepository');
    const pages = await import('../../src/lib/repository/pagesRepository');
    const { site, home } = await createHomeStarter('Fern & Co');
    expect((sites.createSite as any).mock.calls[0][0].slug).toBe('fern-co');
    const pageCfg = (pages.createPage as any).mock.calls[0][0];
    expect(pageCfg).toMatchObject({ kind: 'content', site_id: 'site-9', index_id: '', pipeline_id: '' });
    expect(site.config.home_page_id).toBe(home.id);
    // the composed page is valid: shared header/footer + home sections
    expect(layoutProblems(starterHomeSections(), 'content', starterShared('Fern & Co'))).toEqual([]);
    expect(starterHomeSections().some(s => s.type === 'product-rail')).toBe(false);
  });
});
