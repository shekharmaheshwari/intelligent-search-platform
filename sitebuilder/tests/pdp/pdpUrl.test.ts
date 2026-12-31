// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, beforeEach } from 'vitest';
import { get } from 'svelte/store';
import { pageKind, pdpTab } from '../../src/lib/pdp/pdpStore';
import { builderView } from '../../src/lib/stores/previewStore';
import { restorePdpView, syncPdpViewToUrl, urlWithPdpView } from '../../src/lib/pdp/pdpUrl';

const BASE = `${window.location.origin}/builder?page=p1`;

describe('product page view in the builder URL', () => {
  beforeEach(() => { pageKind.set('search'); pdpTab.set(''); builderView.set('layout'); history.replaceState(null, '', BASE); });

  it('adds view and tab for the product page, and keeps the page', () => {
    expect(urlWithPdpView(BASE, 'product', 'tech')).toBe(`${BASE}&view=product&ptab=tech`);
    expect(urlWithPdpView(`${BASE}&view=product&ptab=tech`, 'search', 'tech')).toBe(BASE);
  });

  it('a refresh with ?view=product opens the product page view on its tab', () => {
    restorePdpView('?page=p1&view=product&ptab=tech');
    expect(get(pageKind)).toBe('product');
    expect(get(pdpTab)).toBe('tech');
    expect(get(builderView)).toBe('preview');
  });

  it('leaves the search page alone without it', () => {
    restorePdpView('?page=p1');
    expect(get(pageKind)).toBe('search');
  });

  it('writes the view as it changes', () => {
    const stop = syncPdpViewToUrl();
    pageKind.set('product'); pdpTab.set('kitchen');
    expect(window.location.search).toBe('?page=p1&view=product&ptab=kitchen');
    pageKind.set('search');
    expect(window.location.search).toBe('?page=p1');
    stop();
  });

  it('keeps the cart page view in the URL and opens it again', () => {
    expect(urlWithPdpView(BASE, 'cart', 'tab1')).toBe(`${BASE}&view=cart`);
    history.replaceState(null, '', `${BASE}&view=cart`);
    restorePdpView();
    expect(get(pageKind)).toBe('cart');
  });
});
