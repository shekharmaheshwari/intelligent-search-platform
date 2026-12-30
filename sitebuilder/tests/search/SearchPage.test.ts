// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, fireEvent, screen } from '@testing-library/svelte';
import SearchPage from '../../src/components/renderer/SearchPage.svelte';
import { defaultPageConfig } from '../../src/lib/types';
import { flush, pipelineResponse, stubFetch } from '../helpers';

// The page keeps the query and tab in the URL; start each test from a clean one.
afterEach(() => { vi.unstubAllGlobals(); history.replaceState(null, '', '/'); });

describe('published page built on a pipeline', () => {
  it('shows a tab per source with counts and cards from the pipeline mapping', async () => {
    const { calls } = stubFetch({
      '/v1/pipelines/p1/search/public': (_u, body) => pipelineResponse(body.tab === 'acc' ? {
        active_tab: 'acc', found: 1,
        hits: [{ document: { id: 'd1' }, _source: 'acc', _card: { title: 'Pad', price: 39 } }],
      } : {}),
      '/v1/pipelines/p1/public': () => ({ tabs: [] }),
      '/v1/analytics/.*': () => ({}),
    });
    const base = defaultPageConfig();
    render(SearchPage, { config: { ...base, pipeline_id: 'p1', chat: { ...base.chat, enabled: true } } });
    await vi.waitFor(() => expect(screen.getAllByRole('tab')).toHaveLength(3));

    const tabs = screen.getAllByRole('tab');
    expect(tabs.map(t => t.textContent?.replace(/\s+/g, ' ').trim())).toEqual(['All 3', 'Phones 2', 'Accessories 1']);
    expect(tabs[0].getAttribute('aria-selected')).toBe('true');
    expect(screen.getByText('Aurora X')).toBeTruthy();       // title from the pipeline's card mapping
    // duplicate document ids from different sources both render
    expect(screen.getByText('Pad')).toBeTruthy();
    // no chat button on All; photo search is only offered when the pipeline says it's ready
    expect(screen.queryByLabelText(/chat/i)).toBeNull();
    expect(calls.some(c => c.path.includes('/search/image') && c.method === 'POST')).toBe(false);
    expect(screen.queryByLabelText(/photo/i)).toBeNull();
    // price sorts stay (cards carry mapped prices); the price-band filter is off for pipelines
    await vi.waitFor(() => expect([...document.querySelectorAll('option')].map(o => o.textContent)).toContain('Price: Low to High'));
    expect(screen.queryByText('$500 and up')).toBeNull();

    await fireEvent.click(tabs[2]);
    await vi.waitFor(() => expect(screen.getAllByRole('tab')[2].getAttribute('aria-selected')).toBe('true'));
    const searches = () => calls.filter(c => c.path === '/v1/pipelines/p1/search/public' && c.body.per_page !== 1);
    await vi.waitFor(() => expect(searches().at(-1)!.body).toMatchObject({ tab: 'acc', page: 1 }));
    await flush();
    expect(screen.queryByText('Aurora X')).toBeNull();
  });

  it('shows each tab its own facets, and chat only where that tab has it', async () => {
    const facetsOf: Record<string, string[]> = { all: ['brand'], phones: ['brand', 'storage'], acc: ['brand', 'colour'] };
    const facet = (name: string) => ({ field_name: name, counts: [{ value: `${name}-1`, count: 1 }] });
    stubFetch({
      '/v1/pipelines/p1/search/public': (_u, body) => pipelineResponse({
        active_tab: body.tab ?? 'all',
        facet_counts: facetsOf[body.tab ?? 'all'].map(facet),
      }),
      '/v1/pipelines/p1/public': () => ({ tabs: [{ key: 'all', label: 'All' },
        { key: 'phones', label: 'Phones' }, { key: 'acc', label: 'Accessories', card_mapping: { title: 'name' } }] }),
      '/v1/analytics/.*': () => ({}),
    });
    render(SearchPage, { config: { ...defaultPageConfig(), pipeline_id: 'p1', facets: ['brand'],
      tabs: { acc: { facets: ['colour'], chat: { enabled: true, title: 'Accessory help' } } } } });
    const headings = () => screen.queryAllByRole('heading', { level: 4 }).map(h => h.textContent);
    await vi.waitFor(() => expect(screen.getAllByRole('tab')).toHaveLength(3));
    await vi.waitFor(() => expect(headings()).toEqual(['Brand']));
    expect(screen.queryByLabelText('Open chat assistant')).toBeNull();      // no chat on All

    await fireEvent.click(screen.getAllByRole('tab')[2]);                   // Accessories: its own list + chat
    await vi.waitFor(() => expect(headings()).toEqual(['Colour']));
    await vi.waitFor(() => expect(screen.getByLabelText('Open chat assistant')).toBeTruthy());

    await fireEvent.click(screen.getAllByRole('tab')[1]);                   // Phones: no settings → all its facets
    await vi.waitFor(() => expect(headings()).toEqual(['Brand', 'Storage']));
    await vi.waitFor(() => expect(screen.queryByLabelText('Open chat assistant')).toBeNull());
  });

  it('with no filters on any tab, no tab gets a sidebar', async () => {
    stubFetch({
      '/v1/pipelines/p1/search/public': (_u, body) => pipelineResponse({ active_tab: body.tab ?? 'all', facet_counts: [] }),
      '/v1/analytics/.*': () => ({}),
    });
    const { container } = render(SearchPage, { config: { ...defaultPageConfig(), pipeline_id: 'p1', facets: [] } });
    await vi.waitFor(() => expect(screen.getAllByRole('tab')).toHaveLength(3));
    await fireEvent.click(screen.getAllByRole('tab')[1]);
    await vi.waitFor(() => expect(screen.getAllByRole('tab')[1].getAttribute('aria-selected')).toBe('true'));
    expect(container.querySelector('aside.sidebar')).toBeNull();
  });

  it('when any tab has filters, every tab keeps the sidebar column', async () => {
    stubFetch({
      '/v1/pipelines/p1/search/public': (_u, body) => pipelineResponse({
        active_tab: body.tab ?? 'all',
        facet_counts: body.tab === 'phones' ? [{ field_name: 'storage', counts: [{ value: '256GB', count: 3 }] }] : [],
      }),
      '/v1/analytics/.*': () => ({}),
    });
    const { container } = render(SearchPage, { config: { ...defaultPageConfig(), pipeline_id: 'p1', facets: [] } });
    await vi.waitFor(() => expect(screen.getAllByRole('tab')).toHaveLength(3));
    // the tabs sit above the sidebar + results row, not inside the results column
    const tabsRow = container.querySelector('.tabs-row')!;
    expect(tabsRow.nextElementSibling?.classList.contains('body-layout')).toBe(true);
    expect(container.querySelector('.grid-area .result-tabs')).toBeNull();

    // All tab: no facets, but the column stays (with a note) so nothing shifts
    await vi.waitFor(() => expect(screen.getByText('No filters for this tab.')).toBeTruthy());
    expect(container.querySelector('aside.sidebar')).not.toBeNull();

    await fireEvent.click(screen.getAllByRole('tab')[1]);   // Phones has a facet
    await vi.waitFor(() => expect(screen.getByRole('heading', { level: 4, name: 'Storage' })).toBeTruthy());
    expect(screen.queryByText('No filters for this tab.')).toBeNull();
    expect(container.querySelector('aside.sidebar')).not.toBeNull();
  });

  it('marks a tab whose source failed', async () => {
    stubFetch({
      '/v1/pipelines/p1/search/public': () => pipelineResponse({
        tabs: [{ key: 'all', label: 'All', found: 2, error: null }, { key: 'acc', label: 'Accessories', found: 0, error: 'timeout' }],
      }),
    });
    render(SearchPage, { config: { ...defaultPageConfig(), pipeline_id: 'p1' } });
    await vi.waitFor(() => expect(screen.getAllByRole('tab')).toHaveLength(2));
    const failed = screen.getAllByRole('tab')[1];
    expect(failed.textContent).toContain('–');
    expect(failed.getAttribute('title')).toMatch(/unavailable/);
  });
});

describe('published page built on an index', () => {
  it('has no tabs', async () => {
    const { calls } = stubFetch({
      '/v1/indexes/i1/search/public': () => ({ hits: [{ document: { id: 'x', title: 'Shoe' } }], found: 1, page: 1 }),
      '/v1/indexes/i1': () => ({ affinity_dimensions: [] }),
      '/v1/indexes/i1/.*': () => ({ facets: {}, enabled: false }),
    });
    render(SearchPage, { config: { ...defaultPageConfig(), index_id: 'i1' } });
    await vi.waitFor(() => expect(screen.getByText('Shoe')).toBeTruthy());
    expect(screen.queryAllByRole('tab')).toHaveLength(0);
    expect(calls.some(c => c.path.startsWith('/v1/pipelines'))).toBe(false);
  });

  // The price check is a search filtered on any price; answer it separately from the page search.
  const priceRoutes = (priceSearch: (body: any) => unknown) => ({
    '/v1/indexes/i1/search/public': (_u: URL, body: any) => body.filters?.price
      ? priceSearch(body)
      : { hits: [{ document: { id: 'x', title: 'Shoe' } }], found: 1, page: 1 },
    '/v1/indexes/i1': () => ({ affinity_dimensions: [] }),
    '/v1/indexes/i1/.*': () => ({ facets: {}, enabled: false }),
  });
  const sortLabels = () => [...document.querySelectorAll('option')].map(o => o.textContent);

  it('shows the price filter and price sorts when the index has prices', async () => {
    const { calls } = stubFetch(priceRoutes(() => ({ hits: [], found: 7, page: 1 })));
    render(SearchPage, { config: { ...defaultPageConfig(), index_id: 'i1' } });
    await vi.waitFor(() => expect(screen.getByText('$500 and up')).toBeTruthy());
    expect(sortLabels()).toContain('Price: Low to High');
    expect(calls.find(c => c.body?.filters?.price)!.body).toMatchObject({ q: '*', per_page: 1, filters: { price: ['0..999999999'] } });
  });

  it('hides the price filter and price sorts when no document has a price', async () => {
    stubFetch(priceRoutes(() => ({ hits: [], found: 0, page: 1 })));
    render(SearchPage, { config: { ...defaultPageConfig(), index_id: 'i1' } });
    await vi.waitFor(() => expect(screen.getByText('Shoe')).toBeTruthy());
    await flush();
    expect(screen.queryByText('$500 and up')).toBeNull();
    expect(sortLabels()).toEqual(['Relevance', 'Popularity']);
  });

  it('hides the price filter when the index has no price field (ISP rejects the filter)', async () => {
    stubFetch(priceRoutes(() => new Response('{"detail":"Could not find a filter field named `price`"}', { status: 400 })));
    render(SearchPage, { config: { ...defaultPageConfig(), index_id: 'i1' } });
    await vi.waitFor(() => expect(screen.getByText('Shoe')).toBeTruthy());
    await flush();
    expect(screen.queryByText('$500 and up')).toBeNull();
  });
});
