// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * The shopper's cart. Its id is kept in localStorage, so the cart survives
 * reloads and is shared by every page on the site. A cart ISP no longer knows
 * (expired or deleted) is replaced by a new one on the next add.
 */
import { writable, get } from 'svelte/store';
import { cartApi, CartApiError, type Cart } from './cartRepository.js';

export const CART_KEY = 'isp-cart-id';

export const cart = writable<Cart | null>(null);
export const cartOpen = writable(false);

function savedId(): string | null {
  try { return localStorage.getItem(CART_KEY); } catch { return null; }
}
function saveId(cartId: string | null) {
  try { cartId ? localStorage.setItem(CART_KEY, cartId) : localStorage.removeItem(CART_KEY); } catch { /* private mode */ }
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

/** Load the saved cart, if any (the cart icon calls this on mount). */
export function loadCart(): Promise<void> {
  return serial(async () => {
    const cartId = savedId();
    if (!cartId) return;
    try {
      cart.set(await cartApi.get(cartId));
    } catch (e) {
      if (e instanceof CartApiError && e.status === 404) { saveId(null); cart.set(null); }
    }
  });
}

async function cartId(): Promise<string> {
  const current = get(cart)?.id ?? savedId();
  if (current) return current;
  const created = await cartApi.create();
  saveId(created.id);
  cart.set(created);
  return created.id;
}

export function addToCart(item: { page_id: string; index_id: string; doc_id: string; quantity?: number }): Promise<void> {
  return serial(async () => {
    try {
      cart.set(await cartApi.add(await cartId(), item));
    } catch (e) {
      if (!(e instanceof CartApiError && e.status === 404 && e.message === 'Cart not found')) throw e;
      saveId(null); cart.set(null);                    // the saved cart is gone: start a new one
      cart.set(await cartApi.add(await cartId(), item));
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

export function formatMoney(cents: number, currency: string): string {
  try {
    return new Intl.NumberFormat(undefined, { style: 'currency', currency: currency || 'USD' }).format(cents / 100);
  } catch {
    return `$${(cents / 100).toFixed(2)}`;
  }
}
