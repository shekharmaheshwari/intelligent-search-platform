// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Links between a storefront search page and its product pages. A product
 * opens on the page's own product page only when its index's design is on.
 */
import type { PageConfig } from '../types.js';
import { designFor } from './pdpDesign.js';

const enc = encodeURIComponent;
const backKey = (pageId: string) => `isp-pdp-back:${pageId}`;
const home = (pageId: string) => `/p/${enc(pageId)}`;

/** The item's product page URL, or '' when products don't open on this page. */
export function productHref(config: PageConfig, pageId: string, item: Record<string, any>): string {
  const indexId = String(item.__source ?? config.index_id ?? '');
  const docId = item.id == null ? '' : String(item.id);
  if (!pageId || !indexId || !docId || !designFor(config, indexId).enabled) return '';
  return `/p/${enc(pageId)}/product?i=${enc(indexId)}&d=${enc(docId)}`;
}

export interface Crumb { label: string; href: string }
interface Left { search: string; tab: { key: string; label: string } | null }

/** Remember where a shopper leaves from (query string and tab), for the breadcrumb and "Back". */
export function rememberSearch(pageId: string, search: string, tab: Left['tab'] = null): void {
  try { sessionStorage.setItem(backKey(pageId), JSON.stringify({ search, tab })); } catch { /* storage off */ }
}

function left(pageId: string): Left | null {
  try {
    const raw = JSON.parse(sessionStorage.getItem(backKey(pageId)) ?? 'null');
    if (!raw || typeof raw !== 'object') return null;
    const search = typeof raw.search === 'string' && raw.search.startsWith('?') ? raw.search : '';
    const t = raw.tab;
    const tab = t && typeof t.key === 'string' && typeof t.label === 'string' && t.key && t.label ? { key: t.key, label: t.label } : null;
    return { search, tab };
  } catch { return null; }
}

/**
 * "Back" and the breadcrumb for a product page: the store, then the tab the
 * shopper came from (pipeline pages), both going back to those results. Opened
 * from elsewhere (a shared link), a pipeline product goes back to its own tab.
 */
export function backTrail(pageId: string, store: string, opts: { pipeline: boolean; indexId: string }): { back: string; crumbs: Crumb[] } {
  const start = home(pageId);
  const from = left(pageId);
  if (!from) {
    const back = opts.pipeline && opts.indexId ? `${start}?tab=${enc(opts.indexId)}` : start;
    return { back, crumbs: [{ label: store, href: start }] };
  }
  const back = start + from.search;
  if (!opts.pipeline || !from.tab) return { back, crumbs: [{ label: store, href: back }] };
  const params = new URLSearchParams(from.search);
  params.delete('tab');
  const rest = params.toString();
  return { back, crumbs: [{ label: store, href: start + (rest ? `?${rest}` : '') }, { label: from.tab.label, href: back }] };
}
