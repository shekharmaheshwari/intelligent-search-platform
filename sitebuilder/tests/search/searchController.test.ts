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
import { activeTab, error, rawItems, tabs, total } from '../../src/lib/stores/searchStore';
import { defaultPageConfig } from '../../src/lib/types';
import type { ProviderQuery, ProviderResult, SearchProvider } from '../../src/lib/search/SearchProvider';

function fakeProvider(kind: 'index' | 'pipeline', answer: (q: ProviderQuery) => ProviderResult) {
  const searches: ProviderQuery[] = [];
  const p: SearchProvider = {
    kind,
    search: vi.fn(async q => { searches.push(q); return answer(q); }),
    searchByImage: vi.fn(async () => answer({} as ProviderQuery)),
    imageSearchAvailable: vi.fn(async () => kind === 'index'),
    baseFacets: vi.fn(async () => ({})),
    suggestions: vi.fn(async () => []),
    affinityDimensions: vi.fn(async () => null),
    sourceOf: d => d.__source ?? 'idx1',
    overviewIndex: t => (kind === 'index' ? 'idx1' : t && t !== 'all' ? t : ''),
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

  it('a failed pipeline search shows the shopper message', async () => {
    const { p } = fakeProvider('pipeline', () => { throw new Error('boom'); });
    ctrl.init({ ...defaultPageConfig(), pipeline_id: 'p1' }, p);
    await ctrl.load('x');
    expect(get(error)).toMatch(/unavailable/);
    expect(get(rawItems)).toEqual([]);
  });
});

describe('searchController with an index (behaviour unchanged)', () => {
  it('has no tabs and records analytics for the index', async () => {
    const { p, searches } = fakeProvider('index', () => ({ docs: [{ id: 'a' }], found: 1, tabs: [], activeTab: null }));
    ctrl.init({ ...defaultPageConfig(), index_id: 'idx1' }, p);
    await ctrl.load('shoes', 1, { pinnedHits: ['z'] });
    expect(searches[0]).toMatchObject({ q: 'shoes', tab: null, pinnedHits: ['z'], perPage: 12 });
    expect(get(tabs)).toEqual([]);
    expect(get(activeTab)).toBeNull();
    expect(logImpressions).toHaveBeenCalledWith('idx1', expect.any(String), 'shoes', [{ doc_id: 'a', rank: 0 }]);
  });

  it('does nothing without a source', async () => {
    ctrl.init({ ...defaultPageConfig() }, null);
    await ctrl.load('x');
    expect(logImpressions).not.toHaveBeenCalled();
  });
});
