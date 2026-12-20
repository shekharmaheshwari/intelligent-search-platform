// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import { progressText, fetchUnit } from '../../../src/components/sources/ingestProgress.helpers';
import type { IngestStatus } from '../../../src/lib/types';

const st = (over: Partial<IngestStatus>): IngestStatus =>
  ({ index_id: 'i', state: 'running', total: 0, indexed: 0, error: '', ...over });

describe('ingest progress text', () => {
  it('shows fetched products without a total until the catalogue is read', () => {
    expect(progressText(st({ crawled: 1200, indexed: 1000 }), fetchUnit('shopify')))
      .toBe('Fetched 1,200 products · 1,000 indexed');
  });

  it('shows a known total for website crawls', () => {
    expect(progressText(st({ crawled: 40, total: 90, indexed: 0 }), fetchUnit('sitemap')))
      .toBe('Fetched 40 / 90 pages · 0 indexed');
  });

  it('adds retries and failures when there are any', () => {
    expect(progressText(st({ state: 'done', indexed: 98, failed: 2, retries: 1 })))
      .toBe('Done — 98 documents indexed · 1 retry · 2 failed');
  });

  it('keeps the old wording for sources that fetch everything first', () => {
    expect(progressText(st({ indexed: 5, total: 10 }))).toBe('Indexing 5 / 10 documents');
  });
});
