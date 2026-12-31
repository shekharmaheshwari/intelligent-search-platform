// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** What the Checkout button shows: whether it can be used, why not, and progress. */
export interface CheckoutView {
  ready:  boolean;
  reason: string;
  busy:   boolean;
  error:  string;
  /** false when ISP has commerce turned off: no button at all, only a short note. */
  available?: boolean;
}

export const checkoutOff = (reason = 'Checkout isn’t set up for this store yet.'): CheckoutView =>
  ({ ready: false, reason, busy: false, error: '' });

export const CHECKOUT_UNAVAILABLE = 'Checkout isn’t available right now.';

/** Commerce is off on this ISP: saved Checkout buttons are not shown. */
export const checkoutUnavailable: CheckoutView = { ready: false, reason: CHECKOUT_UNAVAILABLE, busy: false, error: '', available: false };

/** The view for a published cart page, from the server's answers. */
export function checkoutFor(commerce: boolean, ready: boolean): CheckoutView {
  if (!commerce) return checkoutUnavailable;
  return ready ? { ready: true, reason: '', busy: false, error: '' } : checkoutOff();
}

/** In the builder preview the button is drawn but never starts a checkout. */
export const previewCheckout: CheckoutView = { ready: true, reason: '', busy: false, error: '' };
