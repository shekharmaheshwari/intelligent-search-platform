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

/** Load the saved cart, if any (the cart icon calls this on mount). */
export async function loadCart(): Promise<void> {
  const cartId = savedId();
  if (!cartId) return;
  try {
    cart.set(await cartApi.get(cartId));
  } catch (e) {
    if (e instanceof CartApiError && e.status === 404) { saveId(null); cart.set(null); }
  }
}

async function cartId(): Promise<string> {
  const current = get(cart)?.id ?? savedId();
  if (current) return current;
  const created = await cartApi.create();
  saveId(created.id);
  cart.set(created);
  return created.id;
}

export async function addToCart(item: { page_id: string; index_id: string; doc_id: string; quantity?: number }) {
  try {
    cart.set(await cartApi.add(await cartId(), item));
  } catch (e) {
    if (!(e instanceof CartApiError && e.status === 404 && e.message === 'Cart not found')) throw e;
    saveId(null); cart.set(null);                      // the saved cart is gone: start a new one
    cart.set(await cartApi.add(await cartId(), item));
  }
}

export async function setQuantity(index_id: string, doc_id: string, quantity: number) {
  const c = get(cart);
  if (c) cart.set(await cartApi.setQuantity(c.id, index_id, doc_id, quantity));
}

export async function removeFromCart(index_id: string, doc_id: string) {
  const c = get(cart);
  if (c) cart.set(await cartApi.remove(c.id, index_id, doc_id));
}

export function formatMoney(cents: number, currency: string): string {
  try {
    return new Intl.NumberFormat(undefined, { style: 'currency', currency: currency || 'USD' }).format(cents / 100);
  } catch {
    return `$${(cents / 100).toFixed(2)}`;
  }
}
