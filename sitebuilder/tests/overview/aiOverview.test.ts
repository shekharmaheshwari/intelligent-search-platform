// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, vi, afterEach } from 'vitest';
import { render } from '@testing-library/svelte';
import SearchPage from '../../src/components/renderer/SearchPage.svelte';
import { defaultPageConfig } from '../../src/lib/types';
import { stubFetch } from '../helpers';

afterEach(() => { vi.unstubAllGlobals(); history.replaceState(null, '', '/'); });

describe('AI overview on a page built on one index', () => {
  it('asks for an overview of a text search', async () => {
    history.replaceState(null, '', '/?q=pet+safe+plants');
    const { calls } = stubFetch({
      '/v1/indexes/i1/search/overview': () => new Response('', { status: 200 }),
      '/v1/indexes/i1/search/public': () => ({ hits: [{ document: { id: 'x', title: 'Fern' } }], found: 1, page: 1 }),
      '/v1/indexes/i1': () => ({ affinity_dimensions: [] }),
      '/v1/indexes/i1/.*': () => ({ facets: {}, enabled: false }),
      '/v1/analytics/.*': () => ({}),
    });
    const base = defaultPageConfig();
    render(SearchPage, { config: { ...base, index_id: 'i1', features: { ...base.features, ai_overview: true } } });

    await vi.waitFor(() => expect(calls.some(c => c.path === '/v1/indexes/i1/search/overview')).toBe(true));
    const call = calls.find(c => c.path === '/v1/indexes/i1/search/overview')!;
    expect(call.body).toMatchObject({ q: 'pet safe plants' });
  });
});
