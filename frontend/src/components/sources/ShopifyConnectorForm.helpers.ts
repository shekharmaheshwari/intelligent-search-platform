// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

// State and config building for ShopifyConnectorForm.svelte. The parent keeps the
// state (so it survives wizard step changes) and builds the config on save.

import type { ShopifyConnectorConfig } from '../../lib/types';

export const DEFAULT_API_VERSION = '2026-10';

/**
 * What happens to a token saved earlier. The API never returns it, only
 * ``access_token_saved``: keep it (send null), replace it, or remove it (send "").
 */
export type TokenAction = 'keep' | 'replace' | 'remove';

export interface ShopifyFormState {
  storeUrl:           string;
  /** A new token typed in the form (never the saved one). */
  accessToken:        string;
  /** The connector already has a token stored (encrypted) on the server. */
  tokenSaved:         boolean;
  tokenAction:        TokenAction;
  apiVersion:         string;
  maxProducts:        number;
  includeUnavailable: boolean;
  includeDrafts:      boolean;
}

/** Form state from a saved connector (or an empty one for a new index). */
export function initShopifyForm(c: Record<string, unknown> = {}): ShopifyFormState {
  return {
    storeUrl:           String(c.store_url ?? ''),
    accessToken:        '',
    tokenSaved:         c.access_token_saved === true,
    tokenAction:        'keep',
    apiVersion:         String(c.api_version || DEFAULT_API_VERSION),
    maxProducts:        Number(c.max_products ?? 0),
    includeUnavailable: c.include_unavailable !== false,
    includeDrafts:      c.include_drafts === true,
  };
}

/**
 * Store host the backend will read: "mystore" → "mystore.myshopify.com",
 * a full URL → its host. '' when nothing usable was entered.
 */
export function storeHost(storeUrl: string): string {
  const raw = storeUrl.trim();
  if (!raw) return '';
  try {
    const host = new URL(raw.includes('//') ? raw : `https://${raw}`).hostname.toLowerCase();
    if (!host) return '';
    return host.includes('.') ? host : `${host}.myshopify.com`;
  } catch {
    return '';
  }
}

/** True when the import will use the Admin API (a saved token kept, or a new one typed). */
export function usesAdminApi(s: ShopifyFormState): boolean {
  if (s.tokenSaved && s.tokenAction === 'keep') return true;
  if (s.tokenSaved && s.tokenAction === 'remove') return false;
  return !!s.accessToken.trim();
}

/** ``access_token`` to send: null keeps the saved token, "" removes it, a value replaces it. */
export function tokenToSend(s: ShopifyFormState): string | null {
  const typed = s.accessToken.trim();
  if (!s.tokenSaved) return typed;
  if (s.tokenAction === 'remove') return '';
  if (s.tokenAction === 'replace' && typed) return typed;
  return null;
}

/** Error message for the form, or '' when it can be saved. */
export function validateShopifyForm(s: ShopifyFormState): string {
  if (!s.storeUrl.trim()) return 'Store URL is required';
  if (!storeHost(s.storeUrl)) return 'Enter the store address, e.g. mystore.myshopify.com';
  if (usesAdminApi(s) && !/^\d{4}-\d{2}$/.test(s.apiVersion.trim())) return 'API version looks like 2026-10';
  if (!Number.isInteger(s.maxProducts) || s.maxProducts < 0) return 'Max products must be 0 (all) or more';
  return '';
}

/** The connector config to send to the API. */
export function buildShopifyConfig(s: ShopifyFormState): ShopifyConnectorConfig {
  return {
    type:                'shopify',
    store_url:           s.storeUrl.trim(),
    access_token:        tokenToSend(s),
    api_version:         s.apiVersion.trim() || DEFAULT_API_VERSION,
    max_products:        s.maxProducts,
    include_unavailable: s.includeUnavailable,
    include_drafts:      s.includeDrafts,
  };
}
