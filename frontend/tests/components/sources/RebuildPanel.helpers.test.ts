// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import type { IndexMeta } from '../../../src/lib/types';
import { getExistingSitemap } from '../../../src/components/sources/RebuildPanel.helpers';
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
