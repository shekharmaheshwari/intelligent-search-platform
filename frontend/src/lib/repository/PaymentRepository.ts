// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { req } from '../http';
import type {
  Store, PaymentConnection, PaymentConnectionBody, PaymentConnectionPatch,
} from '../services/payments/payment.types';

const json = (method: string, body: unknown): RequestInit => ({ method, body: JSON.stringify(body) });
const q = (storeId?: string) => (storeId ? `?store_id=${encodeURIComponent(storeId)}` : '');

/** HTTP calls for stores and payment connections (orders live in the Orders app, orders/). Returns the backend's DTOs. */
export const paymentRepository = {
  listStores:   () => req<Store[]>('/stores'),
  createStore:  (name: string) => req<Store>('/stores', json('POST', { name })),
  moveIndex:    (indexId: string, storeId: string) =>
    req<{ index_id: string; store_id: string }>(`/stores/indexes/${encodeURIComponent(indexId)}`, json('PUT', { store_id: storeId })),

  listConnections:  (storeId?: string) => req<PaymentConnection[]>(`/payment-connections${q(storeId)}`),
  createConnection: (body: PaymentConnectionBody) => req<PaymentConnection>('/payment-connections', json('POST', body)),
  updateConnection: (id: string, body: PaymentConnectionPatch) =>
    req<PaymentConnection>(`/payment-connections/${encodeURIComponent(id)}`, json('PATCH', body)),
  deleteConnection: (id: string) => req<void>(`/payment-connections/${encodeURIComponent(id)}`, { method: 'DELETE' }),
};
export type PaymentRepository = typeof paymentRepository;
