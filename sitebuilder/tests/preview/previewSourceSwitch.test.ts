// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
// Regression: when the preview switches source, nothing picked on the old source reaches the new one.
import { describe, it, expect, vi } from 'vitest';
import { get } from 'svelte/store';

vi.mock('../../src/lib/repository/analyticsRepository.js', () => ({ logImpressions: vi.fn(), logClick: vi.fn() }));

import * as ctrl from '../../src/lib/controller/searchController';
import { activeFilters, imageQuery, priceBands, PRICE_BANDS, rawItems, sort, total } from '../../src/lib/stores/searchStore';
import { defaultPageConfig } from '../../src/lib/types';
import type { ProviderQuery, ProviderResult, SearchProvider } from '../../src/lib/search/SearchProvider';

function provider(docs: Record<string, any>[], delay = 0) {
  const searches: ProviderQuery[] = [];
  const answer = async (q: ProviderQuery): Promise<ProviderResult> => {
    searches.push(q);
    if (delay) await new Promise(r => setTimeout(r, delay));
    return { docs, found: docs.length, tabs: [], activeTab: null };
  };
  const p: SearchProvider = {
    kind: 'index',
    search: vi.fn(answer),
    searchByImage: vi.fn(answer),
    imageSearchAvailable: vi.fn(async () => true),
    hasPrices: vi.fn(async () => true),
    baseFacets: vi.fn(async () => ({})),
    suggestions: vi.fn(async () => []),
    affinityDimensions: vi.fn(async () => null),
    sourceOf: () => 'idx',
    overviewIndex: () => 'idx',
    cardMapper: vi.fn(async () => (d: Record<string, any>) => d),
  };
  return { p, searches };
}

describe('switching the preview to another source', () => {
  it('drops filters, price bands, photo query and sort from the old source', async () => {
    const a = provider([{ id: 'a1' }]);
    ctrl.init({ ...defaultPageConfig(), index_id: 'A', facets: ['brand'] }, a.p);
    ctrl.toggleFilter('brand', 'Acme');
    ctrl.togglePriceBand(PRICE_BANDS[0].key);
    imageQuery.set({ dataUrl: 'data:image/png;base64,AA', name: 'p.png' });
    sort.set('price_asc');
    await vi.waitFor(() => expect(a.searches.length).toBeGreaterThan(0));

    const b = provider([{ id: 'b1' }]);
    ctrl.init({ ...defaultPageConfig(), index_id: 'B', facets: [] }, b.p);
    expect(get(activeFilters)).toEqual({});
    expect(get(priceBands)).toEqual([]);
    expect(get(imageQuery)).toBeNull();
    expect(get(sort)).toBe('relevance');

    await ctrl.load('');
    expect(b.p.searchByImage).not.toHaveBeenCalled();
    expect(b.searches.at(-1)?.filters).toEqual({});
    expect(get(rawItems).map(d => d.id)).toEqual(['b1']);
  });

  it('ignores a late answer from the old source', async () => {
    const slow = provider([{ id: 'old' }], 50);
    ctrl.init({ ...defaultPageConfig(), index_id: 'A' }, slow.p);
    const late = ctrl.load('kiwi');

    const b = provider([{ id: 'new' }]);
    ctrl.init({ ...defaultPageConfig(), index_id: 'B' }, b.p);
    await ctrl.load('');
    await late;
    expect(get(rawItems).map(d => d.id)).toEqual(['new']);
    expect(get(total)).toBe(1);
  });
});
