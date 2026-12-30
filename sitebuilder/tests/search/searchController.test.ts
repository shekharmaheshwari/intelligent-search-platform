// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, vi, beforeEach } from 'vitest';
import { get } from 'svelte/store';

const logImpressions = vi.fn();
const logClick = vi.fn();
vi.mock('../../src/lib/repository/analyticsRepository.js', () => ({
  logImpressions: (...a: unknown[]) => logImpressions(...a),
  logClick: (...a: unknown[]) => logClick(...a),
}));

import * as ctrl from '../../src/lib/controller/searchController';
import { activeChat, activeFilters, sidebarColumn, activeTab, error, facets, page, rawItems, shownFacets, tabs, total, totalPages } from '../../src/lib/stores/searchStore';
import { defaultPageConfig } from '../../src/lib/types';
import type { ProviderQuery, ProviderResult, SearchProvider } from '../../src/lib/search/SearchProvider';

function fakeProvider(
  kind: 'index' | 'pipeline',
  answer: (q: ProviderQuery) => ProviderResult,
  base: (tab: string | null) => Record<string, { value: string; count: number }[]> = () => ({}),
) {
  const searches: ProviderQuery[] = [];
  const p: SearchProvider = {
    kind,
    search: vi.fn(async q => { searches.push(q); return answer(q); }),
    searchByImage: vi.fn(async () => answer({} as ProviderQuery)),
    imageSearchAvailable: vi.fn(async () => kind === 'index'),
    hasPrices: vi.fn(async () => kind === 'index'),
    baseFacets: vi.fn(async (tab: string | null) => base(tab)),
    suggestions: vi.fn(async () => []),
    affinityDimensions: vi.fn(async () => null),
    sourceOf: d => d.__source ?? 'idx1',
    overviewIndex: t => (kind === 'index' ? 'idx1' : t && t !== 'all' ? t : ''),
    cardMapper: vi.fn(async (tab: string | null) => (doc: Record<string, any>) => ({ ...doc, __from: tab })),
  };
  return { p, searches };
}

const tabsFor = (active: string): ProviderResult => ({
  docs: [{ id: 'a', __source: 'phones' }, { id: 'b', __source: 'acc' }, { id: 'c', __source: 'phones' }],
  found: 3,
  tabs: [{ key: 'all', label: 'All', found: 3, error: null }, { key: 'phones', label: 'Phones', found: 2, error: null },
         { key: 'acc', label: 'Acc', found: 1, error: 'timeout' }],
  activeTab: active,
});

beforeEach(() => vi.clearAllMocks());

describe('searchController with a pipeline', () => {
  it('shows tabs, switches tab with the same query, and records analytics per source', async () => {
    const { p, searches } = fakeProvider('pipeline', q => tabsFor(q.tab ?? 'all'));
    ctrl.init({ ...defaultPageConfig(), pipeline_id: 'p1' }, p);
    await ctrl.load('charger');
    expect(searches[0].tab).toBeNull();                     // first search: pipeline's default tab
    expect(get(activeTab)).toBe('all');
    expect(get(tabs).map(t => t.key)).toEqual(['all', 'phones', 'acc']);
    expect(get(total)).toBe(3);

    expect(logImpressions.mock.calls.map(c => [c[0], c[3].map((i: any) => i.doc_id)])).toEqual([
      ['phones', ['a', 'c']], ['acc', ['b']],
    ]);

    ctrl.setTab('phones');
    await vi.waitFor(() => expect(searches).toHaveLength(2));
    expect(searches[1]).toMatchObject({ q: 'charger', tab: 'phones', page: 1 });
    await vi.waitFor(() => expect(get(activeTab)).toBe('phones'));
    ctrl.setTab('phones');                                    // same tab: no new search
    expect(searches).toHaveLength(2);

    ctrl.recordClick(get(rawItems)[1], 1);
    expect(logClick).toHaveBeenCalledWith('acc', expect.any(String), 'charger', 'b', 1);
    expect(ctrl.overviewIndex('phones')).toBe('phones');
    expect(ctrl.overviewIndex('all')).toBe('');
  });

  it("doesn't offer All-tab pages the pipeline would refuse", async () => {
    const { p, searches } = fakeProvider('pipeline', q => ({ ...tabsFor('all'), found: 500, maxPage: q.tab === 'acc' ? null : 10 }));
    ctrl.init({ ...defaultPageConfig(), pipeline_id: 'p1' }, p);
    await ctrl.load('x');
    expect(get(totalPages)).toBe(10);                    // not ceil(500 / 12) = 42
    ctrl.goToPage(11);
    expect(searches).toHaveLength(1);                    // past the limit: no request
    ctrl.goToPage(10);
    await vi.waitFor(() => expect(get(page)).toBe(10));
    expect(searches.at(-1)!.page).toBe(10);
  });

  it("switching tab shows that tab's facet values, not the default tab's", async () => {
    const snapshots: Record<string, Record<string, { value: string; count: number }[]>> = {
      default: { brand: [{ value: 'Aurora', count: 5 }, { value: 'Nova', count: 2 }] },
      acc:     { brand: [{ value: 'PadCo', count: 3 }], size: [{ value: 'S', count: 2 }, { value: 'M', count: 1 }] },
    };
    const { p } = fakeProvider('pipeline',
      q => ({ ...tabsFor(q.tab ?? 'all'),
              facetCounts: q.tab === 'acc' ? { brand: [{ value: 'PadCo', count: 1 }] } : { brand: [{ value: 'Aurora', count: 1 }] } }),
      tab => snapshots[tab ?? 'default'] ?? {});
    const cfg = { ...defaultPageConfig(), pipeline_id: 'p1', facets: ['brand', 'size'] };
    ctrl.init(cfg, p);
    await Promise.all([ctrl.load(''), ctrl.loadFacets()]);
    expect(get(facets).size).toEqual([]);                // the default (All) tab has no size facet
    // each tab's snapshot is fetched once (to decide the layout); the default as null
    await vi.waitFor(() => expect(p.baseFacets).toHaveBeenCalledTimes(3));
    expect(p.baseFacets).toHaveBeenCalledWith('acc');

    ctrl.setTab('acc');
    await vi.waitFor(() => expect(get(activeTab)).toBe('acc'));
    await vi.waitFor(() => expect(get(facets).size?.map(v => v.value)).toEqual(['S', 'M']));
    expect(get(facets).brand.map(v => v.value)).toEqual(['PadCo']);

    ctrl.setTab('all');                                  // back to the default: its snapshot is reused
    await vi.waitFor(() => expect(get(activeTab)).toBe('all'));
    await vi.waitFor(() => expect(get(facets).size).toEqual([]));
    expect(p.baseFacets).toHaveBeenCalledTimes(3);       // switching tabs fetched nothing new
  });

  it("each tab shows its own facets and drops filters the new tab can't apply", async () => {
    const { p, searches } = fakeProvider('pipeline',
      q => ({ ...tabsFor(q.tab ?? 'all'), facetCounts: {} }),
      tab => ({ all: { brand: [] }, phones: { brand: [], storage: [] }, acc: { brand: [], colour: [] } } as any)[tab ?? 'all'] ?? {});
    ctrl.init({ ...defaultPageConfig(), pipeline_id: 'p1', facets: ['brand'], tabs: { acc: { facets: ['colour'] } } }, p);
    await ctrl.load('x');
    expect(get(shownFacets)).toEqual(['brand']);

    activeFilters.set({ brand: ['A'] });
    ctrl.setTab('phones');                               // no settings: every facet of Phones, brand kept
    await vi.waitFor(() => expect(get(shownFacets)).toEqual(['brand', 'storage']));
    expect(searches.at(-1)).toMatchObject({ tab: 'phones', filters: { brand: ['A'] } });

    ctrl.setTab('acc');                                  // only colour: the brand filter is dropped
    await vi.waitFor(() => expect(get(shownFacets)).toEqual(['colour']));
    expect(searches.at(-1)).toMatchObject({ tab: 'acc', filters: {} });
    expect(get(activeFilters)).toEqual({});
  });

  it('keeps a sidebar column on every tab when any tab has filters, and none when no tab has', async () => {
    const values = [{ value: 'v', count: 1 }];
    const run = async (base: Record<string, any>, cfg: Record<string, any> = {}) => {
      const { p } = fakeProvider('pipeline', q => tabsFor(q.tab ?? 'all'), tab => base[tab ?? 'all'] ?? {});
      ctrl.init({ ...defaultPageConfig(), pipeline_id: 'p1', facets: [], ...cfg }, p);
      await ctrl.load('x');
      await new Promise(r => setTimeout(r, 0));
      return { col: get(sidebarColumn), p };
    };
    // only Accessories has filters (no tab settings: all of its facets) → column on every tab
    let r = await run({ all: {}, phones: { brand: [] }, acc: { colour: values } });
    expect(r.col).toBe(true);
    // every tab's snapshot once (the default tab's is fetched as null)
    const asked = (r.p.baseFacets as any).mock.calls.map((c: any[]) => c[0]);
    expect(asked).toHaveLength(3);
    expect(asked).toEqual(expect.arrayContaining([null, 'phones', 'acc']));
    // fields exist but have no values anywhere → no column
    expect((await run({ all: { brand: [] }, phones: { brand: [] }, acc: { colour: [] } })).col).toBe(false);
    // Accessories' values are on a field its tab settings leave out → no column
    expect((await run({ acc: { colour: values } }, { tabs: { acc: { facets: ['brand'] } } })).col).toBe(false);
    // the All tab's (shared) facets count too
    expect((await run({ all: { brand: values } }, { facets: ['brand'] })).col).toBe(true);
  });

  it('chat follows the tab: its index answers, with products mapped to cards', async () => {
    const { p } = fakeProvider('pipeline', q => tabsFor(q.tab ?? 'all'));
    ctrl.init({ ...defaultPageConfig(), pipeline_id: 'p1',
      tabs: { acc: { chat: { enabled: true, title: 'Accessory help' } } } }, p);
    await ctrl.load('x');
    expect(get(activeChat)).toBeNull();                  // All tab: no chat

    ctrl.setTab('acc');
    await vi.waitFor(() => expect(get(activeChat)?.indexId).toBe('acc'));
    const chat = get(activeChat)!;
    expect(chat.chat).toMatchObject({ enabled: true, title: 'Accessory help' });
    expect(chat.prepare({ id: 'd' })).toEqual({ id: 'd', __from: 'acc' });

    ctrl.setTab('phones');
    await vi.waitFor(() => expect(get(activeChat)).toBeNull());
  });

  it('a failed pipeline search shows the shopper message', async () => {
    const { p } = fakeProvider('pipeline', () => { throw new Error('boom'); });
    ctrl.init({ ...defaultPageConfig(), pipeline_id: 'p1' }, p);
    await ctrl.load('x');
    expect(get(error)).toMatch(/unavailable/);
    expect(get(rawItems)).toEqual([]);
  });
});

describe('searchController with an index (behaviour unchanged)', () => {
  it("the page's chat answers from the index", async () => {
    const base = defaultPageConfig();
    const { p } = fakeProvider('index', () => ({ docs: [], found: 0, tabs: [], activeTab: null }));
    ctrl.init({ ...base, index_id: 'idx1', chat: { ...base.chat, enabled: true } }, p);
    await vi.waitFor(() => expect(get(activeChat)?.indexId).toBe('idx1'));
    ctrl.init({ ...base, index_id: 'idx1' }, p);
    expect(get(activeChat)).toBeNull();
  });

  it('has no tabs and records analytics for the index', async () => {
    const { p, searches } = fakeProvider('index', () => ({ docs: [{ id: 'a' }], found: 1, tabs: [], activeTab: null }));
    ctrl.init({ ...defaultPageConfig(), index_id: 'idx1' }, p);
    await ctrl.load('shoes', 1, { pinnedHits: ['z'] });
    expect(searches[0]).toMatchObject({ q: 'shoes', tab: null, pinnedHits: ['z'], perPage: 12 });
    expect(get(tabs)).toEqual([]);
    expect(get(activeTab)).toBeNull();
    expect(get(totalPages)).toBe(1);
    expect(get(shownFacets)).toEqual(defaultPageConfig().facets);
    expect(logImpressions).toHaveBeenCalledWith('idx1', expect.any(String), 'shoes', [{ doc_id: 'a', rank: 0 }]);
  });

  it('does nothing without a source', async () => {
    ctrl.init({ ...defaultPageConfig() }, null);
    await ctrl.load('x');
    expect(logImpressions).not.toHaveBeenCalled();
  });
});

describe('opening a pipeline page on a tab (back from a product page)', () => {
  beforeEach(() => history.replaceState(null, '', '/'));

  it('searches that tab first and keeps tab changes in the URL', async () => {
    const { p, searches } = fakeProvider('pipeline', q => tabsFor(q.tab ?? 'all'));
    ctrl.init({ ...defaultPageConfig(), pipeline_id: 'p1' }, p);
    await ctrl.loadOnTab('charger', 'phones');
    expect(searches[0].tab).toBe('phones');
    expect(get(activeTab)).toBe('phones');
    await ctrl.setTab('acc');
    expect(new URLSearchParams(location.search).get('tab')).toBe('acc');
  });

  it('falls back to the default tab when the pipeline no longer has it', async () => {
    history.replaceState(null, '', '/?tab=gone');
    const { p, searches } = fakeProvider('pipeline', q => {
      if (q.tab === 'gone') throw new Error("Unknown tab 'gone'");
      return tabsFor(q.tab ?? 'all');
    });
    ctrl.init({ ...defaultPageConfig(), pipeline_id: 'p1' }, p);
    await ctrl.loadOnTab('charger', 'gone');
    expect(searches.map(s => s.tab)).toEqual(['gone', null]);
    expect(get(activeTab)).toBe('all');
    expect(get(error)).toBeNull();
    expect(new URLSearchParams(location.search).get('tab')).toBeNull();
  });
});
