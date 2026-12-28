// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { vi } from 'vitest';

export type Route = (url: URL, body: any, init: RequestInit) => unknown;

/** Stub fetch: the first route whose path matches answers with JSON; records every call. */
export function stubFetch(routes: Record<string, Route>) {
  const calls: { path: string; method: string; body: any }[] = [];
  const fetch = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input));
    const body = init.body ? JSON.parse(String(init.body)) : undefined;
    calls.push({ path: url.pathname + url.search, method: init.method ?? 'GET', body });
    for (const [pattern, route] of Object.entries(routes)) {
      if (new RegExp(`^${pattern}$`).test(url.pathname)) {
        const out = await route(url, body, init);
        if (out instanceof Response) return out;
        return new Response(JSON.stringify(out), { status: 200, headers: { 'Content-Type': 'application/json' } });
      }
    }
    return new Response('{"detail":"not stubbed"}', { status: 404 });
  });
  vi.stubGlobal('fetch', fetch);
  return { fetch, calls };
}

export const flush = () => new Promise(r => setTimeout(r, 0));

export function pipelineResponse(over: Record<string, unknown> = {}) {
  return {
    active_tab: 'all', found: 3, page: 1,
    tabs: [
      { key: 'all', label: 'All', found: 3, error: null },
      { key: 'phones', label: 'Phones', found: 2, error: null },
      { key: 'acc', label: 'Accessories', found: 1, error: null },
    ],
    hits: [
      { document: { id: 'd1', display: 'Aurora X' }, _source: 'phones', _card: { title: 'Aurora X', price: 799, image: 'a.png' } },
      { document: { id: 'd1', name: 'Pad' }, _source: 'acc', _card: { title: 'Pad', price: 39 } },
      { document: { id: 'd2', display: 'Nova' }, _source: 'phones', _card: { title: 'Nova', price: 499 } },
    ],
    facet_counts: [{ field_name: 'brand', counts: [{ value: 'Aurora', count: 2 }] }],
    ...over,
  };
}
