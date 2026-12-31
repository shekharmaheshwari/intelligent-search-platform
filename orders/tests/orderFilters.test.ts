import { describe, expect, it } from 'vitest';
import {
  DEFAULT_QUERY, dateWindow, fromSearch, pageCount, paymentLink, toApiQuery, toSearch, withFilter,
} from '../src/lib/orderFilters';

const today = new Date(2026, 11, 30);   // 30 Dec 2026, local time

describe('orderFilters', () => {
  it('round-trips through the address bar and keeps it short', () => {
    expect(toSearch(DEFAULT_QUERY)).toBe('');
    const f = { ...DEFAULT_QUERY, q: 'pi_1', status: 'paid' as const, store: 'default', range: 'custom' as const, since: '2026-12-01', until: '2026-12-15', sort: 'total_high' as const, page: 3 };
    expect(fromSearch(toSearch(f))).toEqual(f);
  });

  it('ignores unknown or broken values in the URL', () => {
    expect(fromSearch('?status=bogus&sort=x&range=y&since=12/01&page=-2')).toEqual(DEFAULT_QUERY);
  });

  it('turns ranges into dates counted back from today', () => {
    expect(dateWindow({ ...DEFAULT_QUERY, range: 'today' }, today)).toEqual({ since: '2026-12-30', until: '' });
    expect(dateWindow({ ...DEFAULT_QUERY, range: '7d' }, today)).toEqual({ since: '2026-12-24', until: '' });
    expect(dateWindow({ ...DEFAULT_QUERY, range: '30d' }, today)).toEqual({ since: '2026-12-01', until: '' });
    expect(dateWindow({ ...DEFAULT_QUERY, range: 'all', since: '2026-01-01' }, today)).toEqual({ since: '', until: '' });
  });

  it('builds the API query with paging', () => {
    const qs = new URLSearchParams(toApiQuery({ ...DEFAULT_QUERY, store: 's1', status: 'review', range: '7d', page: 2 }, today));
    expect(Object.fromEntries(qs)).toEqual({ status: 'review', store_id: 's1', since: '2026-12-24', sort: 'newest', offset: '50', limit: '50' });
  });

  it('goes back to page 1 when a filter changes', () => {
    const f = { ...DEFAULT_QUERY, page: 4 };
    expect(withFilter(f, { status: 'paid' }).page).toBe(1);
    expect(withFilter(f, { page: 5 }).page).toBe(5);
    expect(pageCount(0)).toBe(1);
    expect(pageCount(101)).toBe(3);
  });

  it('links Stripe payments to the right dashboard', () => {
    expect(paymentLink({ provider_payment_id: 'pi_123', provider_mode: 'test' })).toBe('https://dashboard.stripe.com/test/payments/pi_123');
    expect(paymentLink({ provider_payment_id: 'pi_123', provider_mode: 'live' })).toBe('https://dashboard.stripe.com/payments/pi_123');
    expect(paymentLink({ provider_payment_id: '', provider_mode: 'test' })).toBe('');
    expect(paymentLink({ provider_payment_id: 'pi_1/../x', provider_mode: 'test' })).toBe('');
  });
});
