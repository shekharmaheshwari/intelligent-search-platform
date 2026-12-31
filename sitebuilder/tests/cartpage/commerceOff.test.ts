// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
// With commerce off on ISP, saved cart pages and return pages must not offer or imply payment.
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen } from '@testing-library/svelte';
import CartPage from '../../src/components/renderer/cart/CartPage.svelte';
import CheckoutResult from '../../src/components/renderer/cart/CheckoutResult.svelte';
import { defaultCartDesign } from '../../src/lib/cartpage/cartDesign';
import { sampleCart } from '../../src/lib/cartpage/sampleCart';
import { checkoutFor, checkoutOff, checkoutUnavailable } from '../../src/lib/cartpage/checkoutView';
import { defaultPageConfig } from '../../src/lib/types';

const config = { ...defaultPageConfig(), index_id: 'i1', page_title: 'Shop' };

afterEach(() => vi.restoreAllMocks());

describe('checkout view from the server answers', () => {
  it('follows commerce first, then readiness', () => {
    expect(checkoutFor(false, true)).toEqual(checkoutUnavailable);
    expect(checkoutFor(true, false)).toEqual(checkoutOff());
    expect(checkoutFor(true, true).ready).toBe(true);
  });
});

describe('cart page with commerce off', () => {
  it('keeps the lines but shows no Checkout button, only a note', () => {
    render(CartPage, { design: defaultCartDesign(), cart: sampleCart(), checkout: checkoutUnavailable });
    expect(screen.getByText('Sample product')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Checkout' })).toBeNull();
    expect(screen.getByText('Checkout isn’t available right now.')).toBeTruthy();
  });
});

describe('return pages with commerce off', () => {
  it('success: says status is unavailable, never failure, and asks not to pay again; no polling', () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch');
    render(CheckoutResult, { config, pageId: 'p1', attemptId: 'a1', kind: 'success', commerce: false });
    expect(screen.getByText(/Payment status is temporarily unavailable/)).toBeTruthy();
    expect(screen.getByText(/don't pay again/)).toBeTruthy();
    expect(screen.queryByText(/failed|cancelled|try again/i)).toBeNull();
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('cancel: explains checkout is unavailable without inviting another payment', () => {
    render(CheckoutResult, { config, pageId: 'p1', attemptId: 'a1', kind: 'cancel', commerce: false });
    expect(screen.getByText('Checkout is unavailable right now')).toBeTruthy();
    expect(screen.getByText(/don't need to pay again/)).toBeTruthy();
    expect(screen.queryByRole('link', { name: 'Back to cart' })).toBeNull();
  });

  it('with commerce on, cancel still offers the saved cart', () => {
    render(CheckoutResult, { config, pageId: 'p1', attemptId: '', kind: 'cancel', commerce: true });
    expect(screen.getByText('Checkout cancelled')).toBeTruthy();
  });
});
