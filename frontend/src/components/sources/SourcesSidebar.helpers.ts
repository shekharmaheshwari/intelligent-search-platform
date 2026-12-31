// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import type { IndexMeta } from '../../lib/types';
import { websiteBadge } from './WebsiteDiscoveryFields.helpers';

/**
 * Return the primary connector URL for sidebar display.
 * For external (catalog write-back) sources returns the Typesense collection name
 * because there is no real fetch URL on those indexes.
 */
export function connectorUrl(idx: IndexMeta): string {
  if (idx.is_external) return idx.external_collection ?? '';
  if (!idx.connectors.length) return '';
  return String(idx.connectors[0].url ?? '');
}

/**
 * Return the connector type badge string shown next to each source row.
 * External sources always show ``typesense``; managed sources show ``rest``, ``sitemap``,
 * ``website`` (following links) or ``page`` (single page).
 * Returns ``''`` when no connector is configured.
 */
export function connectorType(idx: IndexMeta): string {
  if (idx.is_external) return 'typesense';
  if (!idx.connectors.length) return '';
  const c = idx.connectors[0] as Record<string, unknown>;
  if (c.type === 'sitemap') return websiteBadge(c);   // "website" / "page" when not reading a sitemap
  return String(c.type ?? '');
}

/**
 * Filter indexes by a search query, matching against name, description, and connector URL.
 * Returns the original array unchanged when query is empty.
 */
export function filterIndexes(indexes: IndexMeta[], query: string): IndexMeta[] {
  const q = query.trim().toLowerCase();
  if (!q) return indexes;
  return indexes.filter(idx =>
    idx.name.toLowerCase().includes(q) ||
    (idx.description ?? '').toLowerCase().includes(q) ||
    connectorUrl(idx).toLowerCase().includes(q)
  );
}

/**
 * Shorten ``url`` to ``hostname + truncated path`` for compact sidebar display.
 * Falls back to the raw first 36 characters when the value is not a valid URL.
 */
export function shortUrl(url: string): string {
  try {
    const u = new URL(url);
    return u.hostname + u.pathname.slice(0, 28) + (u.pathname.length > 28 ? '…' : '');
  } catch {
    return url.slice(0, 36);
  }
}

/**
 * URL that opens the Site Builder (``sitebuilder/``) in a new tab.
 *
 * - ``indexId`` pre-selects that index in the builder (``?index=``).
 * - ``token`` hands over the ISP login in the URL *fragment* (``#isp_token=``):
 *   the builder runs on its own origin, so it can't read ISP's localStorage,
 *   and a fragment is never sent to any server. The builder stores it and
 *   strips it from the address bar.
 */
export function siteBuilderUrl(base: string, indexId: string | null, token: string | null): string {
  const url = new URL(base);
  if (indexId) url.searchParams.set('index', indexId);
  if (token) url.hash = new URLSearchParams({ isp_token: token }).toString();
  return url.toString();
}

/** URL that opens the Orders app (``orders/``) in a new tab, handing over the login the same way. */
export function ordersAppUrl(base: string, token: string | null): string {
  return siteBuilderUrl(base, null, token);
}
