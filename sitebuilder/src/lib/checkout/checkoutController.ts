// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Start checkout for a cart: ask ISP, and while ISP is still making the
 * payment page (pending), ask again a few times. A click that is retried uses
 * the same key, so it never makes a second payment page.
 */
import { checkoutApi, CheckoutApiError, type AttemptReply } from './checkoutRepository.js';

export type CheckoutResult =
  | { kind: 'redirect'; url: string }
  | { kind: 'error'; message: string };

const KEY = (cartId: string) => `isp-checkout-key:${cartId}`;
const sleep = (ms: number) => new Promise(r => setTimeout(r, ms));

/** One key per cart until checkout gives an answer, so a double click or a retry is the same request. */
function keyFor(cartId: string): string {
  try {
    const saved = sessionStorage.getItem(KEY(cartId));
    if (saved) return saved;
    const key = crypto.randomUUID();
    sessionStorage.setItem(KEY(cartId), key);
    return key;
  } catch { return crypto.randomUUID(); }
}
function forgetKey(cartId: string) { try { sessionStorage.removeItem(KEY(cartId)); } catch { /* storage off */ } }

export async function startCheckout(cartId: string, pageId: string, opts = { tries: 10, waitMs: 1200 }): Promise<CheckoutResult> {
  try {
    let reply: AttemptReply = await checkoutApi.start(cartId, pageId, keyFor(cartId));
    for (let i = 0; reply.status === 'pending' && i < opts.tries; i++) {
      await sleep(opts.waitMs);
      reply = await checkoutApi.attempt(reply.attempt_id);
    }
    if (reply.status === 'open') { forgetKey(cartId); return { kind: 'redirect', url: reply.url }; }
    if (reply.status === 'failed') { forgetKey(cartId); return { kind: 'error', message: reply.message }; }
    return { kind: 'error', message: 'The payment page is taking longer than usual. Please try again in a moment.' };
  } catch (e) {
    if (e instanceof CheckoutApiError && e.status < 500) forgetKey(cartId);
    return { kind: 'error', message: e instanceof Error ? e.message : 'Checkout could not start.' };
  }
}
