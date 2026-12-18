// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, afterEach, vi } from 'vitest';
import { IndexSearchProvider } from '../../src/lib/search/IndexSearchProvider';
import {
  PIPELINE_CARD, PipelineSearchProvider, cardFor, mergeSuggestions, resolvePath, toDocument, toFacetRecord,
} from '../../src/lib/search/PipelineSearchProvider';
import { chatFor, effectiveCard, effectiveFeatures, facetsFor, providerFor } from '../../src/lib/search/pageSource';
import { choiceValue, parseChoice, sourcePatch } from '../../src/lib/search/sourceChoice';
import { defaultPageConfig } from '../../src/lib/types';
import { pipelineResponse, stubFetch } from '../helpers';

afterEach(() => vi.unstubAllGlobals());

const query = { q: 'charger', mode: 'hybrid' as const, filters: { brand: ['A'] }, page: 2, perPage: 12, tab: 'acc' };

describe('IndexSearchProvider (the existing index search, unchanged)', () => {
  it('sends the same request as before and ignores tabs', async () => {
    const { calls } = stubFetch({ '/v1/indexes/idx1/search/public': () => ({ hits: [{ document: { id: 'x' } }], found: 1, page: 2 }) });
    const r = await new IndexSearchProvider('idx1').search({ ...query, pinnedHits: ['p'] });
    expect(calls[0].body).toEqual({ q: 'charger', mode: 'hybrid', page: 2, per_page: 12, filters: { brand: ['A'] }, pinned_hits: ['p'] });
    expect(r).toEqual({ docs: [{ id: 'x' }], found: 1, facetCounts: undefined, tabs: [], activeTab: null });
  });

  it('checks for prices with one counting search, and treats an error as none', async () => {
    stubFetch({ '/v1/indexes/idx1/search/public': (_u, body) => ({ hits: [], found: body.filters.cost ? 3 : 0, page: 1 }) });
    expect(await new IndexSearchProvider('idx1').hasPrices('cost')).toBe(true);
    stubFetch({ '/v1/indexes/idx1/search/public': () => new Response('{}', { status: 400 }) });
    expect(await new IndexSearchProvider('idx1').hasPrices('cost')).toBe(false);
    expect(await new PipelineSearchProvider('p1').hasPrices('__price')).toBe(true);   // mapped card prices
  });

  it('attributes everything to its index', () => {
    const p = new IndexSearchProvider('idx1');
    expect(p.sourceOf({ id: 'x' })).toBe('idx1');
    expect(p.overviewIndex()).toBe('idx1');
  });
});

describe('PipelineSearchProvider', () => {
  it('searches the pipeline with the tab and maps hits, tabs and facets', async () => {
    const { calls } = stubFetch({ '/v1/pipelines/p1/search/public': () => pipelineResponse() });
    const r = await new PipelineSearchProvider('p1').search(query);
    expect(calls[0]).toMatchObject({ method: 'POST', body: { q: 'charger', tab: 'acc', page: 2, per_page: 12, mode: 'hybrid', filters: { brand: ['A'] } } });
    expect(r.tabs.map(t => t.key)).toEqual(['all', 'phones', 'acc']);
    expect(r.activeTab).toBe('all');
    expect(r.facetCounts).toEqual({ brand: [{ value: 'Aurora', count: 2 }] });
    expect(r.docs[0]).toMatchObject({ id: 'd1', __source: 'phones', __title: 'Aurora X', __price: 799, __image: 'a.png' });
  });

  it('passes on the deepest page the tab serves', async () => {
    stubFetch({ '/v1/pipelines/p1/search/public': () => pipelineResponse({ max_page: 10 }) });
    expect((await new PipelineSearchProvider('p1').search(query)).maxPage).toBe(10);
  });

  it("takes a tab's facet snapshot from that tab", async () => {
    const { calls } = stubFetch({ '/v1/pipelines/p1/search/public': () => pipelineResponse() });
    const p = new PipelineSearchProvider('p1');
    await p.baseFacets('acc');
    await p.baseFacets(null);
    expect(calls.map(c => c.body.tab)).toEqual(['acc', null]);
    expect(calls[0].body).toMatchObject({ q: '*', per_page: 1, filters: {} });
  });

  it('browses with "*" and keyword mode when there is no query', async () => {
    const { calls } = stubFetch({ '/v1/pipelines/p1/search/public': () => pipelineResponse() });
    await new PipelineSearchProvider('p1').search({ ...query, q: '', tab: null });
    expect(calls[0].body).toMatchObject({ q: '*', mode: 'lexical', tab: null });
  });

  it('merges typeahead from every source tab, skipping repeats and failures', async () => {
    stubFetch({
      '/v1/pipelines/p1/public': () => ({ tabs: [{ key: 'all', label: 'All' }, { key: 'phones', label: 'Phones' },
                                                 { key: 'acc', label: 'Acc' }, { key: 'broken', label: 'B' }] }),
      '/v1/suggest': url => {
        const id = url.searchParams.get('index_id');
        if (id === 'broken') return new Response('', { status: 500 });
        return { suggestions: id === 'phones' ? [{ text: 'Aurora' }, { text: 'Nova' }] : [{ text: 'aurora' }, { text: 'Pad' }] };
      },
    });
    const s = await new PipelineSearchProvider('p1').suggestions('au', 'sess');
    expect(s.map(x => x.text)).toEqual(['Aurora', 'Nova', 'Pad']);
  });

  it('has no photo search, no personalisation keys, and an overview only on source tabs', async () => {
    const p = new PipelineSearchProvider('p1');
    expect(await p.imageSearchAvailable()).toBe(false);
    expect(await p.affinityDimensions()).toBeNull();
    await expect(p.searchByImage({ image: '', q: '', page: 1, perPage: 1, filters: {} })).rejects.toThrow();
    expect(p.overviewIndex('acc')).toBe('acc');
    expect(p.overviewIndex('all')).toBe('');
    expect(p.overviewIndex(null)).toBe('');
    expect(p.sourceOf(toDocument({ document: {}, _source: 'acc', _card: {} }))).toBe('acc');
  });

  it("maps a source's raw documents to cards like ISP does", async () => {
    const doc = { id: 'x', name: 'Pad', price: { amount: 39 }, images: [{ url: 'a.png' }], title: 'raw' };
    expect(resolvePath(doc, 'images[0].url')).toBe('a.png');
    expect(resolvePath(doc, 'images[3].url')).toBeUndefined();
    expect(resolvePath(doc, 'price.amount.x')).toBeUndefined();
    expect(cardFor(doc, { title: 'name', price: 'price.amount', image: 'images[0].url' }))
      .toMatchObject({ title: 'Pad', price: 39, image: 'a.png' });
    expect(cardFor(doc).title).toBe('raw');                                // unmapped: same-named field

    stubFetch({ '/v1/pipelines/p1/public': () => ({ tabs: [{ key: 'all', label: 'All' },
      { key: 'acc', label: 'Acc', card_mapping: { title: 'name', price: 'price.amount' } }] }) });
    const toCard = await new PipelineSearchProvider('p1').cardMapper('acc');
    expect(toCard(doc)).toMatchObject({ id: 'x', __source: 'acc', __title: 'Pad', __price: 39, __image: undefined });
    const same = await new IndexSearchProvider('i1').cardMapper(null);
    expect(same(doc)).toBe(doc);
  });

  it('helpers', () => {
    expect(toFacetRecord(undefined)).toEqual({});
    expect(mergeSuggestions([[{ text: 'a' }, { text: 'b' }, { text: 'c' }], [{ text: 'd' }]], 3).map(s => s.text))
      .toEqual(['a', 'd', 'b']);
  });
});

describe('page source', () => {
  const base = defaultPageConfig();
  const pipelinePage = { ...base, pipeline_id: 'p1', chat: { ...base.chat, enabled: true } };

  it('picks the provider for what the page is built on', () => {
    expect(providerFor({ index_id: 'i1', pipeline_id: '' })).toBeInstanceOf(IndexSearchProvider);
    expect(providerFor({ index_id: '', pipeline_id: 'p1' })).toBeInstanceOf(PipelineSearchProvider);
    expect(providerFor({ index_id: '', pipeline_id: '' })).toBeNull();
  });

  it('pipeline pages use mapped card fields and drop one-index features', () => {
    expect(effectiveCard(pipelinePage)).toMatchObject(PIPELINE_CARD);
    expect(effectiveCard(pipelinePage).show_price).toBe(base.card.show_price);
    expect(effectiveFeatures(pipelinePage)).toMatchObject({ image_search: false, price_filter: false, ai_overview: true });
    const indexPage = { ...base, index_id: 'i1', chat: { ...base.chat, enabled: true } };
    expect(effectiveCard(indexPage)).toBe(indexPage.card);
    expect(effectiveFeatures(indexPage)).toBe(indexPage.features);
    expect(chatFor(indexPage, null)).toEqual({ indexId: 'i1', chat: indexPage.chat });
    expect(chatFor({ ...indexPage, chat: { ...base.chat, enabled: false } }, null)).toBeNull();
  });

  it('a pipeline page sets facets and chat per tab', () => {
    const page = { ...base, pipeline_id: 'p1', facets: ['brand'], chat: { ...base.chat, enabled: true },
      tabs: { acc: { facets: ['colour'], chat: { enabled: true, title: 'Help' } }, phones: {} } };
    expect(facetsFor(page, 'all', ['x'])).toEqual(['brand']);              // All: the page's (shared) facets
    expect(facetsFor(page, null, ['x'])).toEqual(['brand']);
    expect(facetsFor(page, 'acc', ['brand', 'colour'])).toEqual(['colour']);
    expect(facetsFor(page, 'phones', ['brand', 'storage'])).toEqual(['brand', 'storage']);  // none set: all of the source's
    expect(chatFor(page, 'acc')).toMatchObject({ indexId: 'acc', chat: { enabled: true, title: 'Help', suggestions: true } });
    expect(chatFor(page, 'phones')).toBeNull();
    expect(chatFor(page, 'all')).toBeNull();                               // page-level chat never applies
    expect(chatFor(page, null)).toBeNull();
  });

  it('the builder picker round-trips index and pipeline choices', () => {
    expect(choiceValue({ index_id: 'i1', pipeline_id: '' })).toBe('index:i1');
    expect(choiceValue({ index_id: '', pipeline_id: 'p1' })).toBe('pipeline:p1');
    expect(choiceValue({ index_id: '', pipeline_id: '' })).toBe('');
    expect(sourcePatch(parseChoice('pipeline:p1'))).toEqual({ index_id: '', pipeline_id: 'p1' });
    expect(sourcePatch(parseChoice('index:i1'))).toEqual({ index_id: 'i1', pipeline_id: '' });
    expect(sourcePatch(parseChoice(''))).toEqual({ index_id: '', pipeline_id: '' });
    expect(parseChoice('bogus')).toBeNull();
  });
});
