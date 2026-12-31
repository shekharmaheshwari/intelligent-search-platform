// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Mirrors backend models/store.py, payment_connection.py and checkout.py. */

export interface Store { id: string; name: string; index_ids: string[]; created_at?: string }

export type TaxMode = 'provider' | 'included' | 'none';
export type ShippingMode = 'provider' | 'fixed' | 'none';

export interface PaymentSettings {
  tax_mode: TaxMode;
  shipping_mode: ShippingMode;
  fixed_shipping: number;
  shipping_rate_ids: string[];
  shipping_countries: string[];
  stock_policy: 'block' | 'allow';
  default_currency: string;
}

export interface PaymentConnection {
  id: string; store_id: string; provider: 'stripe'; name: string; mode: 'test' | 'live';
  settings: PaymentSettings; active: boolean;
  secret_key_saved: boolean; webhook_secret_saved: boolean; webhook_path: string;
}

/** Keys are write-only: null keeps the saved value. */
export interface PaymentSecrets { secret_key: string | null; webhook_secret: string | null }

export interface PaymentConnectionBody {
  store_id: string; provider: 'stripe'; name: string; mode: 'test' | 'live';
  settings: PaymentSettings; secrets: PaymentSecrets; active: boolean;
}
export type PaymentConnectionPatch = Partial<Omit<PaymentConnectionBody, 'store_id' | 'provider'>>;
