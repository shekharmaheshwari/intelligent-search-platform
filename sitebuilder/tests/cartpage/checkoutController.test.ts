// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, vi, beforeEach } from 'vitest';

const start = vi.fn();
const attempt = vi.fn();
vi.mock('../../src/lib/checkout/checkoutRepository', async () => {
  const real = await vi.importActual<typeof import('../../src/lib/checkout/checkoutRepository')>('../../src/lib/checkout/checkoutRepository');
  return { ...real, checkoutApi: { start: (...a: unknown[]) => start(...a), attempt: (...a: unknown[]) => attempt(...a) } };
});
const { startCheckout } = await import('../../src/lib/checkout/checkoutController');
const { CheckoutApiError } = await import('../../src/lib/checkout/checkoutRepository');

const fast = { tries: 3, waitMs: 0 };

describe('starting checkout', () => {
  beforeEach(() => { start.mockReset(); attempt.mockReset(); sessionStorage.clear(); });

  it('redirects to the payment page', async () => {
    start.mockResolvedValue({ status: 'open', attempt_id: 'a1', url: 'https://pay.example/s' });
    expect(await startCheckout('c1', 'p1', fast)).toEqual({ kind: 'redirect', url: 'https://pay.example/s' });
  });

  it('waits while the payment page is being made, then redirects', async () => {
    start.mockResolvedValue({ status: 'pending', attempt_id: 'a1' });
    attempt.mockResolvedValueOnce({ status: 'pending', attempt_id: 'a1' })
           .mockResolvedValueOnce({ status: 'open', attempt_id: 'a1', url: 'https://pay.example/s' });
    expect(await startCheckout('c1', 'p1', fast)).toEqual({ kind: 'redirect', url: 'https://pay.example/s' });
    expect(attempt).toHaveBeenCalledTimes(2);
  });

  it('reuses the same key when the shopper tries again after a slow start', async () => {
    start.mockResolvedValue({ status: 'pending', attempt_id: 'a1' });
    attempt.mockResolvedValue({ status: 'pending', attempt_id: 'a1' });
    const first = await startCheckout('c1', 'p1', fast);
    expect(first.kind).toBe('error');
    await startCheckout('c1', 'p1', fast);
    expect(start.mock.calls[0][2]).toBe(start.mock.calls[1][2]);
  });

  it('shows ISP\'s message when checkout is refused', async () => {
    start.mockRejectedValue(new CheckoutApiError(409, 'This item is out of stock'));
    expect(await startCheckout('c1', 'p1', fast)).toEqual({ kind: 'error', message: 'This item is out of stock' });
  });
});
