// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Orders filters: defaults, the address-bar URL (so a filtered list can be
 * bookmarked or opened in a new tab) and the /orders/search query. Pure.
 */
import type { Order } from './orders.types';

export type OrderStatus = 'all' | 'pending' | 'authorized' | 'paid' | 'failed' | 'refunded' | 'review' | 'late';
export type OrderSort = 'newest' | 'oldest' | 'total_high' | 'total_low';
export type OrderRange = 'all' | 'today' | '7d' | '30d' | 'custom';

export interface OrderQuery {
  q: string; status: OrderStatus; store: string; range: OrderRange;
  since: string; until: string;          // YYYY-MM-DD, used when range is custom
  sort: OrderSort; page: number;         // page counts from 1
}

export const PAGE_SIZE = 50;
export const DEFAULT_QUERY: OrderQuery = { q: '', status: 'all', store: '', range: 'all', since: '', until: '', sort: 'newest', page: 1 };

export const STATUSES: [OrderStatus, string][] = [
  ['all', 'All'], ['pending', 'Pending'], ['authorized', 'Awaiting payment'], ['paid', 'Paid'], ['failed', 'Failed'],
  ['refunded', 'Refunded'], ['review', 'Needs review'], ['late', 'Late payment'],
];
export const RANGES: [OrderRange, string][] = [['all', 'Any time'], ['today', 'Today'], ['7d', 'Last 7 days'], ['30d', 'Last 30 days'], ['custom', 'Custom']];
export const SORTS: [OrderSort, string][] = [['newest', 'Newest first'], ['oldest', 'Oldest first'], ['total_high', 'Highest total'], ['total_low', 'Lowest total']];

const DAY = /^\d{4}-\d{2}-\d{2}$/;
const pick = <T extends string>(v: string | null, all: [T, string][], d: T): T => (all.some(([k]) => k === v) ? (v as T) : d);
const day = (v: string | null) => (v && DAY.test(v) ? v : '');

/** Local calendar date as YYYY-MM-DD. */
export function isoDay(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

/** Read filters from the address bar's search string; anything unknown falls back to the default. */
export function fromSearch(search: string): OrderQuery {
  const p = new URLSearchParams(search);
  const page = Number.parseInt(p.get('page') || '1', 10);
  return {
    q: (p.get('q') || '').slice(0, 100),
    status: pick(p.get('status'), STATUSES, 'all'),
    store: p.get('store') || '',
    range: pick(p.get('range'), RANGES, 'all'),
    since: day(p.get('since')), until: day(p.get('until')),
    sort: pick(p.get('sort'), SORTS, 'newest'),
    page: Number.isFinite(page) && page > 0 ? page : 1,
  };
}

/** Address-bar search string with only the filters that differ from the defaults ('' when none). */
export function toSearch(f: OrderQuery): string {
  const p = new URLSearchParams();
  if (f.q.trim()) p.set('q', f.q.trim());
  if (f.status !== 'all') p.set('status', f.status);
  if (f.store) p.set('store', f.store);
  if (f.range !== 'all') p.set('range', f.range);
  if (f.range === 'custom' && f.since) p.set('since', f.since);
  if (f.range === 'custom' && f.until) p.set('until', f.until);
  if (f.sort !== 'newest') p.set('sort', f.sort);
  if (f.page > 1) p.set('page', String(f.page));
  const qs = p.toString();
  return qs ? `?${qs}` : '';
}

/** The date window a range means, counted back from `today` (inclusive on both ends). */
export function dateWindow(f: OrderQuery, today: Date): { since: string; until: string } {
  const back = (days: number) => { const d = new Date(today); d.setDate(d.getDate() - days); return isoDay(d); };
  switch (f.range) {
    case 'today': return { since: isoDay(today), until: '' };
    case '7d':    return { since: back(6), until: '' };
    case '30d':   return { since: back(29), until: '' };
    case 'custom': return { since: f.since, until: f.until };
    default:      return { since: '', until: '' };
  }
}

/** Query string for GET /orders/search. */
export function toApiQuery(f: OrderQuery, today = new Date()): string {
  const p = new URLSearchParams();
  const { since, until } = dateWindow(f, today);
  if (f.q.trim()) p.set('q', f.q.trim());
  if (f.status !== 'all') p.set('status', f.status);
  if (f.store) p.set('store_id', f.store);
  if (since) p.set('since', since);
  if (until) p.set('until', until);
  p.set('sort', f.sort);
  p.set('offset', String((f.page - 1) * PAGE_SIZE));
  p.set('limit', String(PAGE_SIZE));
  return p.toString();
}

/** Change filters: any change other than the page itself goes back to page 1. */
export function withFilter(f: OrderQuery, change: Partial<OrderQuery>): OrderQuery {
  return { ...f, ...change, page: 'page' in change ? change.page ?? 1 : 1 };
}

export const pageCount = (total: number) => Math.max(1, Math.ceil(total / PAGE_SIZE));

/** Link to the payment in the Stripe dashboard, or '' when the order has no payment yet. */
export function paymentLink(o: Pick<Order, 'provider_payment_id' | 'provider_mode'>): string {
  const id = o.provider_payment_id || '';
  if (!/^pi_[A-Za-z0-9]+$/.test(id)) return '';
  return `https://dashboard.stripe.com/${o.provider_mode === 'live' ? '' : 'test/'}payments/${id}`;
}
