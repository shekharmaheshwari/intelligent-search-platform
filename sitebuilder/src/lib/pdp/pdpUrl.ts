// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Keep "designing the product page" (?view=product, and ?ptab= for a pipeline
 * page's source tab) or "designing the cart page" (?view=cart) in the builder
 * URL, so a refresh opens it again.
 */
import { get } from 'svelte/store';
import { pageKind, pdpTab } from './pdpStore.js';
import { showPreview } from '../stores/previewStore.js';

const VIEW = 'view', TAB = 'ptab';

/** Open the product page view the URL names. Call once the page is loaded. */
export function restorePdpView(search = typeof window === 'undefined' ? '' : window.location.search): void {
  const params = new URLSearchParams(search);
  const view = params.get(VIEW);
  if (view === 'cart') { pageKind.set('cart'); showPreview(); return; }
  if (view !== 'product') return;
  const tab = params.get(TAB);
  if (tab) pdpTab.set(tab);
  pageKind.set('product');
  showPreview();
}

/** The builder URL for the current view: other params are kept. */
export function urlWithPdpView(href: string, kind: string, tab: string): string {
  const url = new URL(href);
  if (kind === 'product' || kind === 'cart') url.searchParams.set(VIEW, kind); else url.searchParams.delete(VIEW);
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
