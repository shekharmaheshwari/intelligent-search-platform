// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * The shopper's carts: one per store, ids kept in localStorage, so a cart
 * survives reloads and is shared by the store's pages. A page finds its
 * store's cart through the page key in its URL (/p/<id or slug>). The old
 * single cart (isp-cart-id) is claimed once: ISP binds it to the page's store,
 * or splits it per store. A cart ISP no longer knows is replaced on the next add.
 */
import { writable, get } from 'svelte/store';
import { cartApi, CartApiError, type Cart } from './cartRepository.js';
import { formatMinor } from '../money/currency.js';

/** The old single-cart key, before carts were per store. */
export const CART_KEY = 'isp-cart-id';
const cartKey = (store: string) => `${CART_KEY}:${store}`;
const pageKey = (page: string) => `isp-cart-store:${page}`;

export const cart = writable<Cart | null>(null);
export const cartOpen = writable(false);

function read(key: string): string | null {
  try { return localStorage.getItem(key); } catch { return null; }
}
function write(key: string, value: string | null) {
  try { value ? localStorage.setItem(key, value) : localStorage.removeItem(key); } catch { /* private mode */ }
}

/** The page the shopper is on (/p/<id or slug>…), or '' off a published page. */
export function currentPage(path = typeof window === 'undefined' ? '' : window.location.pathname): string {
  const m = /^\/p\/([^/?#]+)/.exec(path);
  return m ? decodeURIComponent(m[1]) : '';
}

/** Remember a cart: its store's cart, and the pages that lead to that store. */
function remember(c: Cart, ...pages: string[]) {
  const store = c.store_id || 'default';          // an older ISP sends no store
  write(cartKey(store), c.id);
  for (const p of pages) if (p) write(pageKey(p), store);
}

function savedFor(page: string): string | null {
  const store = page ? read(pageKey(page)) : null;
  return store ? read(cartKey(store)) : null;
}

// Cart requests run one at a time, in the order they were made. Each response is
// the server's whole cart, so applying them out of order could show an older
// cart (e.g. one product) after a newer one (two products). Queuing also means
// two quick first adds create one cart.
let queue: Promise<unknown> = Promise.resolve();

function serial<T>(task: () => Promise<T>): Promise<T> {
  const run = queue.then(task, task);
  queue = run.catch(() => undefined);           // a failed change must not block the next one
  return run;
}

/** Load this page's store's cart, if any (the cart icon calls this on mount). */
export function loadCart(page = currentPage()): Promise<void> {
  return serial(async () => {
    if (!page) return;
    const id = savedFor(page);
    if (id) {
      try { cart.set(await cartApi.get(id)); return; } catch (e) {
        if (!(e instanceof CartApiError && e.status === 404)) return;
        const store = read(pageKey(page));
        if (store) write(cartKey(store), null);
        cart.set(null);
      }
    }
    const legacy = read(CART_KEY);
    if (!legacy) return;
    try {
      const claim = await cartApi.claim(legacy, page);
      for (const [store, cartId] of Object.entries(claim.carts)) write(cartKey(store), cartId);
      remember(claim.cart, page);
      cart.set(claim.cart);
    } catch (e) {
      if (!(e instanceof CartApiError && e.status === 404)) return;
    }
    write(CART_KEY, null);
  });
}

/** The cart to add to for a page: the one shown, the saved one for its store, or a new one. */
async function cartFor(pageId: string): Promise<string> {
  const current = get(cart);
  if (current) return current.id;
  const saved = savedFor(currentPage()) ?? savedFor(pageId);
  if (saved) return saved;
  const created = await cartApi.create(pageId);
  remember(created, pageId, currentPage());
  cart.set(created);
  return created.id;
}

function forget(c: Cart | null) {
  if (c) write(cartKey(c.store_id || 'default'), null);
  cart.set(null);
}

export function addToCart(item: { page_id: string; index_id: string; doc_id: string; quantity?: number }): Promise<void> {
  return serial(async () => {
    try {
      const next = await cartApi.add(await cartFor(item.page_id), item);
      remember(next, item.page_id, currentPage());
      cart.set(next);
    } catch (e) {
      const gone = e instanceof CartApiError && e.status === 404 && e.message === 'Cart not found';
      const otherStore = e instanceof CartApiError && e.status === 409 && /another store|claim it first/.test(e.message);
      if (!gone && !otherStore) throw e;
      forget(get(cart));                               // start this store's own cart
      const created = await cartApi.create(item.page_id);
      remember(created, item.page_id, currentPage());
      cart.set(await cartApi.add(created.id, item));
    }
  });
}

export function setQuantity(index_id: string, doc_id: string, quantity: number): Promise<void> {
  return serial(async () => {
    const c = get(cart);
    if (c) cart.set(await cartApi.setQuantity(c.id, index_id, doc_id, quantity));
  });
}

/**
 * Change a line by ``delta`` (+1 / −1). The target is worked out when the queued
 * request runs, from the latest cart, so rapid clicks all count.
 */
export function changeQuantity(index_id: string, doc_id: string, delta: number): Promise<void> {
  return serial(async () => {
    const c = get(cart);
    const line = c?.items.find(i => i.index_id === index_id && i.doc_id === doc_id);
    if (!c || !line) return;
    const target = Math.max(0, Math.min(99, line.quantity + delta));
    if (target !== line.quantity) cart.set(await cartApi.setQuantity(c.id, index_id, doc_id, target));
  });
}

export function removeFromCart(index_id: string, doc_id: string): Promise<void> {
  return serial(async () => {
    const c = get(cart);
    if (c) cart.set(await cartApi.remove(c.id, index_id, doc_id));
  });
}

/** A cart amount (in the currency's minor unit) as text. */
export function formatMoney(minor: number, currency: string): string {
  return formatMinor(minor, currency);
}
