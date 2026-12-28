// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** ISP /v1/carts — open to shoppers; prices are set by ISP from the index, never sent from here. */

const BASE = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';

export interface CartLine {
  index_id: string; doc_id: string; page_id: string; quantity: number;
  unit_price_cents: number; line_total_cents: number; title: string; image: string; url: string;
}
export interface Cart { id: string; currency: string; items: CartLine[]; item_count: number; subtotal_cents: number }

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
  create: () => call('', { method: 'POST' }),
  get: (cartId: string) => call(id(cartId)),
  add: (cartId: string, item: { page_id: string; index_id: string; doc_id: string; quantity?: number }) =>
    call(`${id(cartId)}/items`, { method: 'POST', body: JSON.stringify(item) }),
  setQuantity: (cartId: string, index_id: string, doc_id: string, quantity: number) =>
    call(`${id(cartId)}/items`, { method: 'PATCH', body: JSON.stringify({ index_id, doc_id, quantity }) }),
  remove: (cartId: string, index_id: string, doc_id: string) =>
    call(`${id(cartId)}/items?${new URLSearchParams({ index_id, doc_id })}`, { method: 'DELETE' }),
};
