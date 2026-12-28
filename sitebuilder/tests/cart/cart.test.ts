// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, fireEvent, screen } from '@testing-library/svelte';
import { get } from 'svelte/store';
import { stubFetch, flush } from '../helpers';
import { cart, cartOpen, addToCart, loadCart, CART_KEY, formatMoney } from '../../src/lib/cart/cartStore';
import AddToCartButton from '../../src/components/renderer/AddToCartButton.svelte';
import CartIcon from '../../src/components/renderer/CartIcon.svelte';
import GenericProductCard from '../../src/components/renderer/GenericProductCard.svelte';

const CID = '6f1c2a52-5d1e-4c39-9f43-3f1f7a0f9a10';
const line = { index_id: 'idx1', doc_id: 'p1', page_id: 'pg1', quantity: 1, unit_price_cents: 1999,
               line_total_cents: 1999, title: 'Fern', image: '', url: '' };
const filled = (qty = 1) => ({ id: CID, currency: 'USD', items: [{ ...line, quantity: qty, line_total_cents: 1999 * qty }],
                                item_count: qty, subtotal_cents: 1999 * qty });
const card = { image_field: 'images', title_field: 'title', price_field: 'price', subtitle_field: '',
               badge_field: '', url_field: 'url', show_price: true, show_in_stock: true };

beforeEach(() => { localStorage.clear(); cart.set(null); cartOpen.set(false); });
afterEach(() => vi.unstubAllGlobals());

describe('cart store', () => {
  it('creates a cart on the first add, keeps its id, and never sends a price', async () => {
    const { calls } = stubFetch({
      '/v1/carts': () => ({ id: CID, currency: '', items: [], item_count: 0, subtotal_cents: 0 }),
      [`/v1/carts/${CID}/items`]: () => filled(),
    });
    await addToCart({ page_id: 'pg1', index_id: 'idx1', doc_id: 'p1' });
    expect(localStorage.getItem(CART_KEY)).toBe(CID);
    expect(get(cart)?.item_count).toBe(1);
    expect(calls.map(c => `${c.method} ${c.path}`)).toEqual(['POST /v1/carts', `POST /v1/carts/${CID}/items`]);
    expect(calls[1].body).toEqual({ page_id: 'pg1', index_id: 'idx1', doc_id: 'p1' });
  });

  it('two quick first adds share one new cart', async () => {
    let n = 0;
    const { calls } = stubFetch({
      '/v1/carts': () => { n += 1; return { id: CID, currency: '', items: [], item_count: 0, subtotal_cents: 0 }; },
      [`/v1/carts/${CID}/items`]: () => filled(),
    });
    await Promise.all([
      addToCart({ page_id: 'pg1', index_id: 'idx1', doc_id: 'p1' }),
      addToCart({ page_id: 'pg1', index_id: 'idx1', doc_id: 'p2' }),
    ]);
    expect(n).toBe(1);
    expect(calls.filter(c => c.path === `/v1/carts/${CID}/items`)).toHaveLength(2);
    expect(localStorage.getItem(CART_KEY)).toBe(CID);
  });

  it('applies overlapping changes in order, so an older cart never replaces a newer one', async () => {
    localStorage.setItem(CART_KEY, CID);
    cart.set({ id: CID, currency: 'USD', items: [], item_count: 0, subtotal_cents: 0 });
    const one = filled(1);
    const two = { ...filled(1), items: [...filled(1).items, { ...line, doc_id: 'p2' }], item_count: 2 };
    let inFlight = 0, maxInFlight = 0, n = 0;
    stubFetch({
      [`/v1/carts/${CID}/items`]: async () => {
        inFlight += 1; maxInFlight = Math.max(maxInFlight, inFlight);
        const first = ++n === 1;
        await new Promise(r => setTimeout(r, first ? 30 : 0));   // the first answer is slow
        inFlight -= 1;
        return new Response(JSON.stringify(first ? one : two), { status: 200 });
      },
    });
    await Promise.all([
      addToCart({ page_id: 'pg1', index_id: 'idx1', doc_id: 'p1' }),
      addToCart({ page_id: 'pg1', index_id: 'idx1', doc_id: 'p2' }),
    ]);
    expect(maxInFlight).toBe(1);                     // the second request waited for the first
    expect(get(cart)?.item_count).toBe(2);           // the newest cart is what shows
  });

  it('keeps going after a failed change', async () => {
    localStorage.setItem(CART_KEY, CID);
    cart.set({ id: CID, currency: 'USD', items: [], item_count: 0, subtotal_cents: 0 });
    let n = 0;
    stubFetch({ [`/v1/carts/${CID}/items`]: () => (++n === 1
      ? new Response('{"detail":"This item is out of stock"}', { status: 409 }) : filled()) });
    const results = await Promise.allSettled([
      addToCart({ page_id: 'pg1', index_id: 'idx1', doc_id: 'gone' }),
      addToCart({ page_id: 'pg1', index_id: 'idx1', doc_id: 'p1' }),
    ]);
    expect(results.map(r => r.status)).toEqual(['rejected', 'fulfilled']);
    expect(get(cart)?.item_count).toBe(1);
  });

  it('starts a new cart when the saved one is gone', async () => {
    localStorage.setItem(CART_KEY, 'old-cart');
    const NEW = '11111111-2222-4333-8444-555555555555';
    stubFetch({
      '/v1/carts/old-cart/items': () => new Response('{"detail":"Cart not found"}', { status: 404 }),
      '/v1/carts': () => ({ id: NEW, currency: '', items: [], item_count: 0, subtotal_cents: 0 }),
      [`/v1/carts/${NEW}/items`]: () => ({ ...filled(), id: NEW }),
    });
    await addToCart({ page_id: 'pg1', index_id: 'idx1', doc_id: 'p1' });
    expect(localStorage.getItem(CART_KEY)).toBe(NEW);
    expect(get(cart)?.id).toBe(NEW);
  });

  it('loads the saved cart, and forgets one ISP no longer has', async () => {
    localStorage.setItem(CART_KEY, CID);
    stubFetch({ [`/v1/carts/${CID}`]: () => filled(2) });
    await loadCart();
    expect(get(cart)?.item_count).toBe(2);
    stubFetch({ [`/v1/carts/${CID}`]: () => new Response('{"detail":"Cart not found"}', { status: 404 }) });
    await loadCart();
    expect(localStorage.getItem(CART_KEY)).toBeNull();
  });

  it('formats cents in the cart currency', () => {
    expect(formatMoney(129900, 'USD')).toMatch(/1,299\.00/);
  });
});

describe('Add to cart button', () => {
  it('adds the item, opens the cart and shows an error ISP sends', async () => {
    stubFetch({
      '/v1/carts': () => ({ id: CID, currency: '', items: [], item_count: 0, subtotal_cents: 0 }),
      [`/v1/carts/${CID}/items`]: () => new Response('{"detail":"This item is out of stock"}', { status: 409 }),
    });
    render(AddToCartButton, { pageId: 'pg1', indexId: 'idx1', docId: 'p1' });
    await fireEvent.click(screen.getByText('Add to cart'));
    await flush(); await flush();
    expect(screen.getByRole('alert').textContent).toBe('This item is out of stock');
  });

  it('does not follow the card link, and is off for out-of-stock items', async () => {
    stubFetch({
      '/v1/carts': () => ({ id: CID, currency: '', items: [], item_count: 0, subtotal_cents: 0 }),
      [`/v1/carts/${CID}/items`]: () => filled(),
    });
    const { component } = render(GenericProductCard, {
      item: { id: 'p1', title: 'Fern', price: 19.99, url: 'https://shop.test/fern', in_stock: true },
      card, cartPageId: 'pg1', cartIndexId: 'idx1',
    });
    const clicks = vi.fn();
    component.$on('cardclick', clicks);
    const btn = screen.getByText('Add to cart');
    const ev = new MouseEvent('click', { bubbles: true, cancelable: true });
    btn.dispatchEvent(ev);
    expect(ev.defaultPrevented).toBe(true);
    expect(clicks).not.toHaveBeenCalled();
    await flush(); await flush();
    expect(get(cart)?.item_count).toBe(1);
    expect(get(cartOpen)).toBe(true);
  });

  it('is hidden unless the page turns the cart on', () => {
    render(GenericProductCard, { item: { id: 'p1', title: 'Fern', price: 5 }, card });
    expect(screen.queryByText('Add to cart')).toBeNull();
  });

  it('is disabled for an out-of-stock item', () => {
    render(GenericProductCard, { item: { id: 'p1', title: 'Fern', price: 5, in_stock: false }, card,
                                 cartPageId: 'pg1', cartIndexId: 'idx1' });
    expect((screen.getByText('Add to cart') as HTMLButtonElement).disabled).toBe(true);
  });
});

describe('Cart icon', () => {
  it('shows the count, and changes quantities from the cart panel', async () => {
    localStorage.setItem(CART_KEY, CID);
    const { calls } = stubFetch({
      [`/v1/carts/${CID}`]: () => filled(2),
      [`/v1/carts/${CID}/items`]: (_u, body) => filled(body.quantity),
    });
    render(CartIcon);
    await flush(); await flush();
    expect(screen.getByLabelText('Cart, 2 items').textContent).toContain('2');
    await fireEvent.click(screen.getByLabelText('Cart, 2 items'));
    expect(screen.getByText('Fern')).toBeTruthy();
    await fireEvent.click(screen.getByLabelText('Increase'));
    await flush();
    expect(calls.at(-1)).toMatchObject({ method: 'PATCH', body: { index_id: 'idx1', doc_id: 'p1', quantity: 3 } });
    expect(screen.getByLabelText('Cart, 3 items')).toBeTruthy();
  });

  it('counts every rapid + click', async () => {
    localStorage.setItem(CART_KEY, CID);
    const { calls } = stubFetch({
      [`/v1/carts/${CID}`]: () => filled(1),
      [`/v1/carts/${CID}/items`]: async (_u, body) => { await new Promise(r => setTimeout(r, 10)); return filled(body.quantity); },
    });
    render(CartIcon);
    await flush(); await flush();
    await fireEvent.click(screen.getByLabelText('Cart, 1 item'));
    const plus = screen.getByLabelText('Increase');
    await fireEvent.click(plus);
    await fireEvent.click(plus);                       // before the first answer arrives
    await new Promise(r => setTimeout(r, 60));
    expect(calls.filter(c => c.method === 'PATCH').map(c => c.body.quantity)).toEqual([2, 3]);
    expect(screen.getByLabelText('Cart, 3 items')).toBeTruthy();
  });

  it('says the cart is empty', async () => {
    render(CartIcon);
    await fireEvent.click(screen.getByLabelText('Cart, 0 items'));
    expect(screen.getByText('Your cart is empty.')).toBeTruthy();
  });
});
