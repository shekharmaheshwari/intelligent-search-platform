// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * ISP checkout API. ISP prices the cart itself and talks to the payment
 * system; the browser only asks to start and is sent to the payment page.
 */
const BASE = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';
const enc = encodeURIComponent;

/** open: go to url. pending: the payment page is being made, ask again. failed: start again. */
export type AttemptReply =
  | { status: 'open'; attempt_id: string; url: string }
  | { status: 'pending'; attempt_id: string }
  | { status: 'failed'; attempt_id: string; message: string };

export class CheckoutApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function call(path: string, init: RequestInit = {}): Promise<AttemptReply> {
  const res = await fetch(`${BASE}/v1${path}`, { ...init, headers: { 'Content-Type': 'application/json', ...(init.headers ?? {}) } });
  if (res.ok) return res.json();
  let message = 'Checkout could not start. Please try again.';
  try { const d = (await res.json()).detail; if (typeof d === 'string') message = d; } catch { /* not JSON */ }
  throw new CheckoutApiError(res.status, message);
}

export const checkoutApi = {
  start: (cartId: string, pageId: string, idempotencyKey: string) =>
    call(`/carts/${enc(cartId)}/checkout`, { method: 'POST', body: JSON.stringify({ page_id: pageId, idempotency_key: idempotencyKey }) }),
  attempt: (attemptId: string) => call(`/checkout/attempts/${enc(attemptId)}`),
};

export interface OrderStatus { order_id: string; status: string; total_minor: number; currency: string }

export async function fetchOrderStatus(attemptId: string): Promise<OrderStatus> {
  const res = await fetch(`${BASE}/v1/checkout/attempts/${enc(attemptId)}/order`);
  if (!res.ok) throw new CheckoutApiError(res.status, 'Order not found');
  return res.json();
}

export async function fetchCheckoutReady(pageId: string): Promise<boolean> {
  try {
    const res = await fetch(`${BASE}/v1/checkout/available?${new URLSearchParams({ page_id: pageId })}`);
    return res.ok && (await res.json()).ready === true;
  } catch { return false; }
}
