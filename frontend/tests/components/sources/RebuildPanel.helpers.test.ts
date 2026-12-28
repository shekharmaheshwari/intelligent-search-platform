// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import type { IndexMeta } from '../../../src/lib/types';
import { getExistingSitemap, parseCurl } from '../../../src/components/sources/RebuildPanel.helpers';
import { initWebsiteForm } from '../../../src/components/sources/WebsiteConnectorForm.helpers';

const indexWith = (connector: Record<string, unknown>) =>
  ({ connectors: [{ type: 'sitemap', ...connector }] }) as unknown as IndexMeta;

describe('getExistingSitemap', () => {
  it('keeps the saved discovery mode so Rebuild preselects it', () => {
    const pre = getExistingSitemap(indexWith({
      url: 'https://x.test/docs/', discovery: 'links', max_depth: 3, pages_per_worker: 500, max_workers: 4,
    }));
    const form = initWebsiteForm(pre as Record<string, unknown>);
    expect(form.discovery).toBe('links');
    expect(form.maxDepth).toBe(3);
    expect(form.pagesPerWorker).toBe(500);
    expect(form.maxWorkers).toBe(4);
  });

  it('falls back to sitemap for connectors saved before discovery existed', () => {
    const pre = getExistingSitemap(indexWith({ url: 'https://x.test/sitemap.xml' }));
    expect(initWebsiteForm(pre as Record<string, unknown>).discovery).toBe('sitemap');
  });
});

describe('parseCurl', () => {
  it('finds the URL after -X and other flags', () => {
    const r = parseCurl(`curl -X POST -s 'https://api.example.com/items' -H 'Authorization: Bearer T' -d '{"key": "value"}'`);
    expect(r.error).toBeUndefined();
    expect(r).toMatchObject({ method: 'POST', url: 'https://api.example.com/items', body: '{"key": "value"}' });
    expect(JSON.parse(r.headersRaw)).toEqual({ Authorization: 'Bearer T' });
  });

  it('ignores URLs inside header values and handles a plain GET', () => {
    const r = parseCurl(`curl -H 'Referer: https://ref.test' https://api.test/x`);
    expect(r).toMatchObject({ method: 'GET', url: 'https://api.test/x' });
  });

  it('reports non-curl text and a missing URL', () => {
    expect(parseCurl('wget x').error).toBe('Must start with "curl"');
    expect(parseCurl('curl -X GET').error).toBe('Could not find URL');
  });
});
