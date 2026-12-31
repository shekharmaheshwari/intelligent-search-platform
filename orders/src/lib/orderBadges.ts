// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Status badges for an order. Must match the backend's status filter (services/domain/order_search.py). */
import type { Order } from './orders.types';

export type OrderBadge = 'paid' | 'authorized' | 'pending' | 'failed' | 'refunded' | 'review' | 'late';
const CLOSED = new Set(['failed_local', 'expired', 'abandoned']);

export function badgesOf(o: Pick<Order, 'needs_review' | 'late_payment' | 'payment_status' | 'attempt_status'>): OrderBadge[] {
  const out: OrderBadge[] = [];
  if (o.needs_review) out.push('review');
  if (o.late_payment) out.push('late');
  const p = o.payment_status;
  if (p === 'paid') out.push('paid');
  // Checkout finished but the money hasn't arrived (e.g. a bank debit still settling): not paid, don't fulfil.
  else if (p === 'authorized') out.push('authorized');
  else if (p === 'failed') out.push('failed');
  else if (p === 'refunded' || p === 'partially_refunded') out.push('refunded');
  else out.push(CLOSED.has(o.attempt_status) ? 'failed' : 'pending');
  return out;
}

const LABELS: Partial<Record<OrderBadge, string>> = { review: 'needs review', late: 'late payment', authorized: 'awaiting payment' };
export const badgeLabel = (b: OrderBadge) => LABELS[b] ?? b;

/** Only a verified paid order gets a receipt; anything else prints as an unpaid order summary. */
export const isPaid = (o: Pick<Order, 'payment_status'>) => o.payment_status === 'paid';
