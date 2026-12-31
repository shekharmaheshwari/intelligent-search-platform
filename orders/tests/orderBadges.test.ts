import { describe, expect, it } from 'vitest';
import { badgeLabel, badgesOf, isPaid } from '../src/lib/orderBadges';

const o = (x: Partial<Parameters<typeof badgesOf>[0]>) =>
  ({ needs_review: false, late_payment: false, payment_status: 'none', attempt_status: 'open', ...x });

describe('badgesOf', () => {
  it('matches the backend status buckets', () => {
    expect(badgesOf(o({ payment_status: 'paid' }))).toEqual(['paid']);
    expect(badgesOf(o({ payment_status: 'paid', needs_review: true, late_payment: true }))).toEqual(['review', 'late', 'paid']);
    expect(badgesOf(o({ attempt_status: 'expired' }))).toEqual(['failed']);
    expect(badgesOf(o({ payment_status: 'partially_refunded' }))).toEqual(['refunded']);
    expect(badgesOf(o({}))).toEqual(['pending']);
    expect(badgeLabel('review')).toBe('needs review');
  });

  it('never shows an authorized (not yet paid) order as paid', () => {
    expect(badgesOf(o({ payment_status: 'authorized' }))).toEqual(['authorized']);
    expect(badgeLabel('authorized')).toBe('awaiting payment');
    expect(isPaid({ payment_status: 'authorized' })).toBe(false);
    expect(isPaid({ payment_status: 'paid' })).toBe(true);
  });
});
