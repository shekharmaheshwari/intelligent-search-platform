// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** HTTP calls to the ISP API for orders and stores. */
import { authHeaders, markUnauthorized } from './auth';
import type { Order, OrderPage, Store } from './orders.types';

const BASE: string = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}/v1${path}`, { headers: authHeaders() });
  if (res.status === 401) markUnauthorized();
  if (!res.ok) {
    let detail = '';
    try { const d = (await res.json()).detail; if (typeof d === 'string') detail = d; } catch { /* not JSON */ }
    throw new Error(detail || `ISP GET ${path} → HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const ordersRepository = {
  /** `query` is a ready query string (see orderFilters.toApiQuery). */
  search:     (query: string) => get<OrderPage>(`/orders/search${query ? `?${query}` : ''}`),
  get:        (id: string) => get<Order>(`/orders/${encodeURIComponent(id)}`),
  listStores: () => get<Store[]>('/stores'),
};
