// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

// Progress wording for ingest / rebuild jobs, shared by the create wizard, the
// Rebuild dialog and the Overview tab. Streaming sources (website crawl,
// Shopify) report items fetched (``crawled``) ahead of items indexed; Shopify
// learns its total only once the whole catalogue has been read.

import type { IngestStatus } from '../../lib/types';

/** What a connector type fetches, for progress text. */
export function fetchUnit(connectorType: string | undefined): string {
  if (connectorType === 'shopify') return 'products';
  if (connectorType === 'sitemap') return 'pages';
  if (connectorType === 's3') return 'records';
  return 'items';
}

/** " · 3 retries · 1 failed", or '' when both are zero. */
export function problemsText(s: Pick<IngestStatus, 'retries' | 'failed'>): string {
  const parts: string[] = [];
  if (s.retries) parts.push(`${s.retries.toLocaleString()} ${s.retries === 1 ? 'retry' : 'retries'}`);
  if (s.failed) parts.push(`${s.failed.toLocaleString()} failed`);
  return parts.length ? ` · ${parts.join(' · ')}` : '';
}

/** One-line status for a running or finished job. */
export function progressText(s: IngestStatus, unit = 'items'): string {
  const n = (x: number | undefined) => (x ?? 0).toLocaleString();
  if (s.state === 'done') return `Done — ${n(s.indexed)} documents indexed${problemsText(s)}`;
  if (s.state === 'error') return `Error: ${s.error}`;
  if (s.state === 'queued') return 'Queued…';
  if (s.crawled) {
    const of = s.total ? ` / ${n(s.total)}` : '';
    return `Fetched ${n(s.crawled)}${of} ${unit} · ${n(s.indexed)} indexed${problemsText(s)}`;
  }
  return `Indexing ${n(s.indexed)} / ${s.total ? n(s.total) : '…'} documents${problemsText(s)}`;
}
