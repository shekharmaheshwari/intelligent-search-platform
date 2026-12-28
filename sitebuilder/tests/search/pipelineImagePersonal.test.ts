// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, afterEach, vi } from 'vitest';
import { PipelineSearchProvider } from '../../src/lib/search/PipelineSearchProvider';
import { fetchSourcesAffinityDimensions } from '../../src/lib/repository/pipelineRepository';
import { getHistory, recordView, setAffinityDimensions } from '../../src/lib/services/actionHistoryService';
import { pipelineResponse, stubFetch } from '../helpers';

afterEach(() => vi.unstubAllGlobals());

const query = { q: '', mode: 'hybrid' as const, filters: {}, page: 1, perPage: 12, tab: 'all' };

describe('pipeline personalisation', () => {
  it('sends the shopper history with the search, and leaves it out when empty', async () => {
    const { calls } = stubFetch({ '/v1/pipelines/p1/search/public': () => pipelineResponse() });
    const p = new PipelineSearchProvider('p1');
    await p.search({ ...query, actionHistory: [{ type: 'view', item_id: 'd1', category: 'phones' }] });
    await p.search({ ...query, actionHistory: [] });
    expect(calls[0].body.action_history).toEqual([{ type: 'view', item_id: 'd1', category: 'phones' }]);
    expect(calls[1].body).not.toHaveProperty('action_history');
  });

  it("keeps each source's own dimensions, read without a login, skipping unreadable sources", async () => {
    const { calls } = stubFetch({
      '/v1/pipelines/p1/public': () => ({ tabs: [{ key: 'all', label: 'All' }, { key: 'a', label: 'A' },
        { key: 'b', label: 'B' }, { key: 'c', label: 'C' }], default_tab: 'all' }),
      '/v1/indexes/a/affinity-dimensions/public': () => ({ dimensions: [{ field: 'category' }, { field: 'brand' }] }),
      '/v1/indexes/b/affinity-dimensions/public': () => ({ dimensions: [{ field: 'category' }, { field: 'colour', action_key: 'color' }] }),
      '/v1/indexes/c/affinity-dimensions/public': () => new Response('{}', { status: 500 }),
    });
    const dims = await new PipelineSearchProvider('p1').affinityDimensions();
    expect(dims).toEqual({
      a: [{ field: 'category' }, { field: 'brand' }],
      b: [{ field: 'category' }, { field: 'colour', action_key: 'color' }],
    });
    expect(calls.some(c => /^\/v1\/indexes\/[abc]$/.test(c.path))).toBe(false);   // never the admin route
  });

  it('falls back to the index config on ISP builds without the public endpoint', async () => {
    stubFetch({ '/v1/indexes/x': () => ({ affinity_dimensions: [{ field: 'brand' }] }) });
    expect(await fetchSourcesAffinityDimensions(['x'])).toEqual({ x: [{ field: 'brand' }] });
  });

  it('gives no dimensions when no source can be read', async () => {
    stubFetch({ '/v1/indexes/x/affinity-dimensions/public': () => new Response('{}', { status: 500 }) });
    expect(await fetchSourcesAffinityDimensions(['x'])).toEqual({});
  });
});

describe('recording a view with per-source dimensions', () => {
  const card = { price_field: 'price', badge_field: '', subtitle_field: '' };
  const tier = (budget_max: number, mid_max: number) =>
    [{ field: 'price_tier', derived_from: 'price', thresholds: { budget_max, mid_max } }];

  afterEach(() => { setAffinityDimensions(null); localStorage.clear(); });

  it("uses the clicked item's source thresholds when sources share a key", () => {
    setAffinityDimensions({ cheap: tier(10, 20), lux: tier(500, 1000) });
    recordView({ id: 'l1', price: 300 }, card, 'lux');
    recordView({ id: 'c1', price: 300 }, card, 'cheap');
    const [c1, l1] = getHistory();
    expect(l1.price_tier).toBe('budget');     // under 500 in the lux source
    expect(c1.price_tier).toBe('premium');    // over 20 in the cheap source
  });

  it("records only the item's source keys, and a single-source page needs no source", () => {
    setAffinityDimensions({ a: [{ field: 'brand' }], b: [{ field: 'colour' }] });
    recordView({ id: 'x', brand: 'Acme', colour: 'red' }, card, 'a');
    expect(getHistory()[0]).toMatchObject({ brand: 'Acme' });
    expect(getHistory()[0]).not.toHaveProperty('colour');

    setAffinityDimensions({ only: [{ field: 'colour' }] });
    recordView({ id: 'y', colour: 'blue' }, card);
    expect(getHistory()[0]).toMatchObject({ colour: 'blue' });
  });
});

describe('pipeline photo search', () => {
  it('searches the active tab by image and maps hits like a text search', async () => {
    const { calls } = stubFetch({ '/v1/pipelines/p1/search/image/public': () => pipelineResponse() });
    const r = await new PipelineSearchProvider('p1').searchByImage({
      image: 'data:image/png;base64,AA==', q: 'red', page: 1, perPage: 12, filters: { brand: ['A'] }, tab: 'acc',
    });
    expect(calls[0]).toMatchObject({ method: 'POST', body: {
      image: 'data:image/png;base64,AA==', q: 'red', tab: 'acc', page: 1, per_page: 12, filters: { brand: ['A'] } } });
    expect(r.tabs.map(t => t.key)).toEqual(['all', 'phones', 'acc']);
    expect(r.docs[0]).toMatchObject({ id: 'd1', __source: 'phones', __title: 'Aurora X' });
  });

  it('is available when the pipeline says so, and not on errors', async () => {
    stubFetch({ '/v1/pipelines/p1/search/image/public': () => ({ enabled: true, sources: ['a'] }) });
    expect(await new PipelineSearchProvider('p1').imageSearchAvailable()).toBe(true);
    stubFetch({ '/v1/pipelines/p1/search/image/public': () => new Response('{}', { status: 404 }) });
    expect(await new PipelineSearchProvider('p1').imageSearchAvailable()).toBe(false);
  });
});
