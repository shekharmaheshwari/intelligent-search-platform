// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { SwrCache } from '../../src/lib/rails/railCache';
import { clearRailCache, findRails, loadRails, railCacheKey, railQuery, type RailContext } from '../../src/lib/rails/loadRails';
import { railProblems } from '../../src/lib/layout/rails';
import { filtersFromText, filtersToText } from '../../src/lib/layout/filterText';
import { layoutProblems } from '../../src/lib/layout/validate';
import type { Section } from '../../src/lib/layout/schema';

const rail = (id: string, content: Record<string, unknown> = {}, visible = true): Section =>
  ({ id, role: id, type: 'product-rail', region: 'tail', visible, content, style: { variant: 'row', settings: {} } });

const CARD = { image_field: 'img', title_field: 'name', price_field: 'price', subtitle_field: '', badge_field: '', url_field: 'url' };

function fakeFetch(handler: (url: string, body: any) => any, delayMs = 0) {
  return vi.fn(async (url: string, init: RequestInit) => {
    if (delayMs) await new Promise((r, j) => {
      const t = setTimeout(r, delayMs);
      init.signal?.addEventListener('abort', () => { clearTimeout(t); j(Object.assign(new Error('timeout'), { name: 'TimeoutError' })); });
    });
    const out = handler(url, JSON.parse(String(init.body)));
    if (out instanceof Error) return new Response('no', { status: 500 });
    return new Response(JSON.stringify(out), { status: 200 });
  });
}

const hits = (n: number) => ({ hits: Array.from({ length: n }, (_, i) => ({ document: { id: `p${i}`, name: `Plant ${i}`, price: 10 + i, img: 'https://i.test/x.jpg', secret: 'x' } })) });

const ctx = (over: Partial<RailContext> = {}): RailContext => ({
  api: 'http://isp.test', sections: [], card: CARD, defaultSource: { index_id: 'idx' },
  searchPath: '/s/g/shop', searchSource: { index_id: 'idx' }, ...over,
});

beforeEach(() => clearRailCache());

describe('SwrCache', () => {
  it('serves fresh, then stale while refreshing once, then reloads', async () => {
    let now = 0;
    const c = new SwrCache<number>({ ttl: 60, maxStale: 100, maxEntries: 10, now: () => now });
    let calls = 0;
    let release: () => void = () => {};
    let gate: Promise<void> = Promise.resolve();
    const f = async () => { calls++; await gate; return calls; };
    expect(await c.get('k', f)).toBe(1);
    now = 30; expect(await c.get('k', f)).toBe(1);            // fresh
    gate = new Promise(r => { release = r; });
    now = 70; expect(await c.get('k', f)).toBe(1);            // stale: served at once, refresh starts
    expect(await c.get('k', f)).toBe(1);                       // still refreshing: no second request
    expect(calls).toBe(2);
    release(); await new Promise(r => setTimeout(r, 0));
    expect(await c.get('k', f)).toBe(2);
    gate = Promise.resolve();
    now = 500; expect(await c.get('k', f)).toBe(3);            // too old: waits for a fresh one
  });
  it('does not cache failures', async () => {
    const c = new SwrCache<number>({ ttl: 60, maxStale: 0, maxEntries: 10 });
    expect(await c.get('k', async () => { throw new Error('x'); })).toBeNull();
    expect(await c.get('k', async () => 5)).toBe(5);
  });
});

describe('rail validation', () => {
  it('checks source, count and filters', () => {
    expect(railProblems({ source: { index_id: 'a' }, count: 24, filters: { t: ['x'] } }, 's')).toEqual([]);
    expect(railProblems({ source: { index_id: 'a', pipeline_id: 'b' } }, 's')).toHaveLength(1);
    expect(railProblems({ count: 25 }, 's')).toHaveLength(1);
    expect(railProblems({ filters: { t: 'x' } }, 's')).toHaveLength(1);
    const five = Array.from({ length: 5 }, (_, i) => rail(`r${i}`));
    expect(layoutProblems(five, 'content').join()).toMatch(/product-rail/);
  });
  it('filters round-trip through text', () => {
    expect(filtersFromText('product_type: Tree, Shrub\nbad line\nvendor: A')).toEqual({ product_type: ['Tree', 'Shrub'], vendor: ['A'] });
    expect(filtersToText({ a: ['1', '2'] })).toBe('a: 1, 2');
    expect(filtersFromText('  ')).toBeUndefined();
  });
});

describe('loadRails', () => {
  it('searches each visible rail (max 4, also in columns) with no shopper context', async () => {
    const f = fakeFetch(() => hits(3));
    const cols: Section = { ...rail('c'), type: 'columns', content: {}, children: [[{ ...rail('in-col'), region: undefined }], []] };
    const sections = [rail('a', { query: 'fern', filters: { type: ['Tree'] }, count: 3 }), rail('hidden', {}, false), cols,
                      rail('b'), rail('c2'), rail('e')];
    expect(findRails(sections).map(s => s.id)).toEqual(['a', 'in-col', 'b', 'c2']);
    const out = await loadRails(ctx({ sections, fetchFn: f as any }));
    expect(Object.keys(out).sort()).toEqual(['a', 'b', 'c2', 'in-col']);
    const [url, init] = f.mock.calls[0];
    expect(url).toBe('http://isp.test/v1/indexes/idx/search/public');
    expect(init.credentials).toBe('omit');
    expect(Object.keys(init.headers as object)).toEqual(['Content-Type']);
    const body = JSON.parse(String(init.body));
    expect(body).toEqual({ q: 'fern', mode: 'hybrid', page: 1, per_page: 3, filters: { type: ['Tree'] } });
    expect(body.action_history).toBeUndefined();
    // only card fields reach the page
    expect(out.a.items[0]).toMatchObject({ id: 'p0', __title: 'Plant 0', __price: 10 });
    expect(JSON.stringify(out.a.items)).not.toContain('secret');
  });

  it('shop all keeps the query and needs the search page on the same source', async () => {
    const f = fakeFetch(() => hits(2));
    const sections = [rail('a', { query: 'fern tree' }), rail('b', { source: { index_id: 'other' } })];
    const out = await loadRails(ctx({ sections, fetchFn: f as any }));
    expect(out.a.shopAll).toBe('/s/g/shop?q=fern%20tree');
    expect(out.b.shopAll).toBe('');
    clearRailCache();
    const none = await loadRails(ctx({ sections, fetchFn: f as any, searchPath: '' }));
    expect(none.a.shopAll).toBe('');
  });

  it('hides failed, empty and source-less rails, and logs them', async () => {
    const errors: string[] = [];
    const f = fakeFetch(url => (url.includes('bad') ? new Error('x') : url.includes('empty') ? { hits: [] } : hits(1)));
    const out = await loadRails(ctx({
      sections: [rail('ok'), rail('bad', { source: { index_id: 'bad' } }), rail('empty', { source: { index_id: 'empty' } })],
      fetchFn: f as any, onError: (id, r) => errors.push(`${id}:${r}`),
    }));
    expect(Object.keys(out)).toEqual(['ok']);
    expect(errors).toEqual(['bad:HTTP 500']);
    const none = await loadRails(ctx({ sections: [rail('x')], defaultSource: null, fetchFn: f as any, onError: (id, r) => errors.push(`${id}:${r}`) }));
    expect(none).toEqual({});
    expect(errors).toContain('x:no source');
  });

  it('a slow rail times out at 1.5 s and the rest still render', async () => {
    const errors: string[] = [];
    const slow = fakeFetch(() => hits(1), 5000);
    const fast = fakeFetch(() => hits(1));
    const f = vi.fn((url: string, init: RequestInit) => (url.includes('slow') ? slow(url, init) : fast(url, init)));
    const t0 = Date.now();
    const out = await loadRails(ctx({ sections: [rail('fast'), rail('slow', { source: { index_id: 'slow' } })],
                                      fetchFn: f as any, onError: (id, r) => errors.push(`${id}:${r}`) }));
    expect(Date.now() - t0).toBeLessThan(2400);
    expect(Object.keys(out)).toEqual(['fast']);
    expect(errors).toEqual(['slow:timed out']);
  });

  it('stops waiting after the 2.5 s budget', async () => {
    // Ignores the abort signal: only the page budget can cut it off.
    const f = vi.fn(async () => { await new Promise(r => setTimeout(r, 4000)); return new Response(JSON.stringify(hits(1))); });
    const errors: string[] = [];
    const t0 = Date.now();
    const out = await loadRails(ctx({ sections: [rail('a')], fetchFn: f as any, onError: (id, r) => errors.push(`${id}:${r}`) }));
    expect(Date.now() - t0).toBeGreaterThanOrEqual(2400);
    expect(Date.now() - t0).toBeLessThan(3500);
    expect(out).toEqual({});
    expect(errors[0]).toMatch(/budget/);
  }, 10_000);

  it('caches by source, query, filters and count', async () => {
    const f = fakeFetch(() => hits(1));
    const c = ctx({ fetchFn: f as any });
    await loadRails({ ...c, sections: [rail('a', { query: 'x' })] });
    await loadRails({ ...c, sections: [rail('a', { query: 'x' })] });
    expect(f).toHaveBeenCalledTimes(1);
    const key = (content: Record<string, unknown>, src: object = { index_id: 'idx' }) => railCacheKey(c, src, railQuery(rail('a', content)));
    const keys = new Set([key({ query: 'x' }), key({ query: 'y' }), key({ query: 'x', count: 4 }),
                          key({ query: 'x', filters: { t: ['1'] } }), key({ query: 'x' }, { index_id: 'other' })]);
    expect(keys.size).toBe(5);
  });

  it('pipeline rails use the mapped card values', async () => {
    const f = fakeFetch(() => ({ hits: [{ document: { id: 'd1', raw: 1 }, _source: 'i1', _card: { title: 'Mapped', price: 5 } }] }));
    const out = await loadRails(ctx({ sections: [rail('p', { source: { pipeline_id: 'pl' } })], fetchFn: f as any }));
    expect(f.mock.calls[0][0]).toBe('http://isp.test/v1/pipelines/pl/search/public');
    expect(out.p.items[0]).toMatchObject({ id: 'd1', __title: 'Mapped', __price: 5 });
  });
});
