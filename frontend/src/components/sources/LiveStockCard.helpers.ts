// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import type { LiveStockSettings } from '../../lib/liveStockApi';
import { parseKeyValueJson, validateAuth, withAuthDefaults } from './RestAuthFields.helpers';
import type { RestAuthConfig } from '../../lib/types';

/** Auth fields that are secrets: the API returns them blank with ``<field>_saved``. */
export const SECRET_FIELDS = ['key_value', 'client_secret', 'password', 'refresh_token'] as const;
type Secret = typeof SECRET_FIELDS[number];

export interface LiveStockForm {
  source: LiveStockSettings['source'];
  url: string; method: string; headersRaw: string; body: string;
  auth: RestAuthConfig;
  saved: Record<Secret, boolean>;
  available_path: string; quantity_path: string; price_path: string; currency_path: string;
  timeout_s: number; cache_s: number; on_error: 'allow' | 'refuse';
}

export function initLiveStockForm(s: Partial<LiveStockSettings> = {}): LiveStockForm {
  const raw = (s.auth ?? {}) as Record<string, unknown>;
  const saved = Object.fromEntries(SECRET_FIELDS.map(f => [f, !!raw[`${f}_saved`]])) as Record<Secret, boolean>;
  const auth = withAuthDefaults(Object.fromEntries(Object.entries(raw).filter(([k]) => !k.endsWith('_saved'))));
  return {
    source: s.source ?? 'none',
    url: s.url ?? '', method: s.method ?? 'GET',
    headersRaw: JSON.stringify(s.headers ?? {}, null, 2), body: s.body ?? '',
    auth, saved,
    available_path: s.available_path ?? '', quantity_path: s.quantity_path ?? '',
    price_path: s.price_path ?? '', currency_path: s.currency_path ?? '',
    timeout_s: s.timeout_s ?? 1.5, cache_s: s.cache_s ?? 5, on_error: s.on_error ?? 'allow',
  };
}

/** '' when the form can be saved. A saved secret left blank counts as set. */
export function validateLiveStockForm(f: LiveStockForm): string {
  if (f.source !== 'rest') return '';
  if (!/^https?:\/\/\S+$/.test(f.url.trim())) return 'Enter the inventory API\'s full URL (https://…)';
  const h = parseKeyValueJson(f.headersRaw);
  if (h.error) return `Headers: ${h.error}`;
  if (!f.available_path.trim() && !f.quantity_path.trim() && !f.price_path.trim())
    return 'Give at least one response path: in stock, quantity or price';
  const withSaved = { ...f.auth };
  for (const k of SECRET_FIELDS) if (!withSaved[k] && f.saved[k]) withSaved[k] = 'saved';
  return validateAuth(withSaved);
}

/** Save body: a blank secret that is already saved is sent as null, which keeps it. */
export function buildLiveStockBody(f: LiveStockForm) {
  const auth: Record<string, unknown> = { ...f.auth };
  // With auth set to None, blank secrets are sent as "" so saved ones are removed.
  if (f.auth.type !== 'none') for (const k of SECRET_FIELDS) if (!f.auth[k] && f.saved[k]) auth[k] = null;
  return {
    source: f.source, url: f.url.trim(), method: f.method as 'GET' | 'POST' | 'PUT',
    headers: parseKeyValueJson(f.headersRaw).value, body: f.body,
    auth,
    available_path: f.available_path.trim(), quantity_path: f.quantity_path.trim(),
    price_path: f.price_path.trim(), currency_path: f.currency_path.trim(),
    timeout_s: Number(f.timeout_s), cache_s: Number(f.cache_s), on_error: f.on_error,
  };
}

export function formatCents(cents: number | null, currency: string): string {
  if (cents === null) return '—';
  try { return new Intl.NumberFormat(undefined, { style: 'currency', currency: currency || 'USD' }).format(cents / 100); }
  catch { return (cents / 100).toFixed(2); }
}
