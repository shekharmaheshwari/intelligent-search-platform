// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Pure helpers for the Payments settings: the editable form state, its checks
 * (the same rules the backend enforces), the request body, and order display.
 * Keys are never pre-filled: the form only shows whether one is saved.
 */
import type { PaymentConnection, PaymentConnectionBody, TaxMode, ShippingMode } from './payment.types';

export interface ConnectionForm {
  name: string; mode: 'test' | 'live'; active: boolean;
  taxMode: TaxMode | ''; shippingMode: ShippingMode | '';
  fixedShipping: string;               // in major units, as typed (e.g. "4.99")
  rateIds: string; countries: string;  // comma separated
  stockPolicy: 'block' | 'allow'; currency: string;
  secretKey: string; webhookSecret: string;
}

const ZERO = new Set('BIF CLP DJF GNF ISK JPY KMF KRW PYG RWF UGX UYI VND VUV XAF XOF XPF'.split(' '));
const THREE = new Set('BHD IQD JOD KWD LYD OMR TND'.split(' '));
export const exponent = (c: string) => (ZERO.has((c || '').toUpperCase()) ? 0 : THREE.has((c || '').toUpperCase()) ? 3 : 2);

const list = (s: string) => s.split(',').map(x => x.trim()).filter(Boolean);

/** Form state for a saved connection, or a blank one (tax and shipping must be chosen). */
export function formFrom(c?: PaymentConnection | null): ConnectionForm {
  const s = c?.settings;
  const cur = s ? s.default_currency : 'USD';          // a real value, not just a placeholder
  return {
    name: c?.name ?? 'Stripe', mode: c?.mode ?? 'test', active: c?.active ?? true,
    taxMode: s?.tax_mode ?? '', shippingMode: s?.shipping_mode ?? '',
    fixedShipping: s ? (s.fixed_shipping / 10 ** exponent(cur || 'USD')).toFixed(exponent(cur || 'USD')) : '0',
    rateIds: (s?.shipping_rate_ids ?? []).join(', '), countries: (s?.shipping_countries ?? []).join(', '),
    stockPolicy: s?.stock_policy ?? 'block', currency: cur,
    secretKey: '', webhookSecret: '',
  };
}

/** Problems to fix before saving; empty when the form is ready. */
export function validate(f: ConnectionForm, saved?: PaymentConnection | null): string[] {
  const errs: string[] = [];
  if (!f.name.trim()) errs.push('Give the connection a name');
  if (!f.taxMode) errs.push('Choose how tax is handled');
  if (!f.shippingMode) errs.push('Choose how shipping is handled');
  if (f.shippingMode === 'provider' && !list(f.rateIds).length) errs.push('Add at least one Stripe shipping rate id (shr_…)');
  if (list(f.rateIds).some(r => !r.startsWith('shr_'))) errs.push('Shipping rate ids start with shr_');
  if (f.shippingMode && f.shippingMode !== 'none' && !list(f.countries).length) errs.push('List the countries you ship to');
  if (list(f.countries).some(c => !/^[A-Za-z]{2}$/.test(c))) errs.push('Countries are two-letter codes, e.g. US');
  if (f.shippingMode === 'fixed' && !(Number(f.fixedShipping) >= 0)) errs.push('Fixed shipping must be a number');
  if (!/^[A-Za-z]{3}$/.test(f.currency.trim())) errs.push('Set the default currency (three letters, e.g. USD); it is used when products carry none');
  const key = f.secretKey.trim();
  if (key && !/^(sk|rk)_(test|live)_/.test(key)) errs.push('The secret key starts with sk_test_, sk_live_, rk_test_ or rk_live_');
  if (key && !key.includes(`_${f.mode}_`)) errs.push(`This is not a ${f.mode} key`);
  if (f.webhookSecret.trim() && !f.webhookSecret.trim().startsWith('whsec_')) errs.push('The webhook secret starts with whsec_');
  if (!saved?.secret_key_saved && !key) errs.push('Add the secret key');
  return errs;
}

/** Checkout stays off until the webhook secret is saved (only verified webhooks confirm payments). */
export const needsWebhookSecret = (c?: PaymentConnection | null) => !!c && !c.webhook_secret_saved;

/** The request body; an empty key field keeps the saved key (sent as null). */
export function bodyOf(f: ConnectionForm, storeId: string): PaymentConnectionBody {
  const cur = f.currency.trim().toUpperCase();
  return {
    store_id: storeId, provider: 'stripe', name: f.name.trim(), mode: f.mode, active: f.active,
    settings: {
      tax_mode: f.taxMode as TaxMode, shipping_mode: f.shippingMode as ShippingMode,
      fixed_shipping: f.shippingMode === 'fixed' ? Math.round(Number(f.fixedShipping) * 10 ** exponent(cur || 'USD')) : 0,
      shipping_rate_ids: f.shippingMode === 'provider' ? list(f.rateIds) : [],
      shipping_countries: f.shippingMode === 'none' ? [] : list(f.countries).map(c => c.toUpperCase()),
      stock_policy: f.stockPolicy, default_currency: cur,
    },
    secrets: { secret_key: f.secretKey.trim() || null, webhook_secret: f.webhookSecret.trim() || null },
  };
}

/** The full webhook URL to paste into the provider, from the API base. */
export function webhookUrl(apiBase: string, path: string): string {
  return `${apiBase.replace(/\/v1\/?$/, '')}${path}`;
}
