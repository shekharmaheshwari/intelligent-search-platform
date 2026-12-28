// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** ISP /v1/indexes/{id}/live-stock — where the cart reads an item's real stock and price. */
import { apiRequest } from './api';
import type { RestAuthConfig } from './types';

export type LiveStockSource = 'none' | 'shopify' | 'rest';

export interface LiveStockSettings {
  source: LiveStockSource;
  url: string; method: 'GET' | 'POST' | 'PUT'; headers: Record<string, string>; body: string;
  /** Secrets come back blank, with ``<field>_saved`` telling whether one is stored. */
  auth: RestAuthConfig & Partial<Record<`${string}_saved`, boolean>>;
  available_path: string; quantity_path: string; price_path: string; currency_path: string;
  timeout_s: number; cache_s: number; on_error: 'allow' | 'refuse';
}

export interface LiveStockResult {
  available: boolean | null; quantity: number | null; price_cents: number | null;
  currency: string; source: string; elapsed_ms: number;
}

export type LiveStockTest = { ok: true; result: LiveStockResult } | { ok: false; error: string };

const path = (id: string) => `/indexes/${encodeURIComponent(id)}/live-stock`;

export const liveStockApi = {
  get: (indexId: string) => apiRequest<LiveStockSettings>(path(indexId)),
  /** In ``auth``, a secret sent as null keeps the saved one. */
  save: (indexId: string, body: Omit<LiveStockSettings, 'auth'> & { auth: Record<string, unknown> }) =>
    apiRequest<LiveStockSettings>(path(indexId), { method: 'PUT', body: JSON.stringify(body) }),
  test: (indexId: string, docId: string) =>
    apiRequest<LiveStockTest>(`${path(indexId)}/test`, { method: 'POST', body: JSON.stringify({ doc_id: docId }) }),
};
