// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Keep "designing the product page" in the builder URL (?view=product, and
 * ?ptab= for a pipeline page's source tab), so a refresh opens it again.
 */
import { get } from 'svelte/store';
import { pageKind, pdpTab } from './pdpStore.js';
import { showPreview } from '../stores/previewStore.js';

const VIEW = 'view', TAB = 'ptab';

/** Open the product page view the URL names. Call once the page is loaded. */
export function restorePdpView(search = typeof window === 'undefined' ? '' : window.location.search): void {
  const params = new URLSearchParams(search);
  if (params.get(VIEW) !== 'product') return;
  const tab = params.get(TAB);
  if (tab) pdpTab.set(tab);
  pageKind.set('product');
  showPreview();
}

/** The builder URL for the current view: other params are kept. */
export function urlWithPdpView(href: string, kind: string, tab: string): string {
  const url = new URL(href);
  if (kind === 'product') url.searchParams.set(VIEW, 'product'); else url.searchParams.delete(VIEW);
  if (kind === 'product' && tab) url.searchParams.set(TAB, tab); else url.searchParams.delete(TAB);
  return url.href;
}

/** From now on, write the view to the URL as it changes (no reload, no history entry). */
export function syncPdpViewToUrl(): () => void {
  const write = () => {
    const next = urlWithPdpView(window.location.href, get(pageKind), get(pdpTab));
    if (next !== window.location.href) history.replaceState(history.state, '', next);
  };
  const a = pageKind.subscribe(write), b = pdpTab.subscribe(write);
  return () => { a(); b(); };
}
