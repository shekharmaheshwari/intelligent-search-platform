// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** ISP /v1/carts — open to shoppers; prices are set by ISP from the index, never sent from here. */

const BASE = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';

export interface CartLine {
  /** Kept while the line exists; a product removed and added again is a new line. */
  line_id?: string;
  index_id: string; doc_id: string; page_id: string; quantity: number;
  unit_price_cents: number; line_total_cents: number; title: string; image: string; url: string;
}
/** Amounts are in the currency's minor unit (see lib/money/currency.ts). */
export interface Cart {
  id: string; currency: string; items: CartLine[]; item_count: number; subtotal_cents: number;
  /** The store the cart belongs to ('' for an old cart not yet claimed). */
  store_id?: string;
  version?: number;
}
export interface CartClaim { cart: Cart; carts: Record<string, string> }

export class CartApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function call(path: string, init: RequestInit = {}): Promise<Cart> {
  const res = await fetch(`${BASE}/v1/carts${path}`, {
    ...init, headers: { 'Content-Type': 'application/json', ...(init.headers ?? {}) },
  });
  if (!res.ok) {
    let detail = 'Something went wrong with the cart.';
    try { const j = await res.json(); if (typeof j.detail === 'string') detail = j.detail; } catch { /* not JSON */ }
    throw new CartApiError(res.status, detail);
  }
  return res.json();
}

const id = (c: string) => `/${encodeURIComponent(c)}`;

export const cartApi = {
  create: (pageId?: string) => call('', { method: 'POST', body: JSON.stringify(pageId ? { page_id: pageId } : {}) }),
  claim: async (cartId: string, pageId: string): Promise<CartClaim> => {
    const res = await fetch(`${BASE}/v1/carts${id(cartId)}/claim`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ page_id: pageId }),
    });
    if (!res.ok) throw new CartApiError(res.status, 'Could not load the cart');
    return res.json();
  },
  get: (cartId: string) => call(id(cartId)),
  add: (cartId: string, item: { page_id: string; index_id: string; doc_id: string; quantity?: number }) =>
    call(`${id(cartId)}/items`, { method: 'POST', body: JSON.stringify(item) }),
  setQuantity: (cartId: string, index_id: string, doc_id: string, quantity: number) =>
    call(`${id(cartId)}/items`, { method: 'PATCH', body: JSON.stringify({ index_id, doc_id, quantity }) }),
  remove: (cartId: string, index_id: string, doc_id: string) =>
    call(`${id(cartId)}/items?${new URLSearchParams({ index_id, doc_id })}`, { method: 'DELETE' }),
};
