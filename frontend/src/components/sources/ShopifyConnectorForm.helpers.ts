// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

// State and config building for ShopifyConnectorForm.svelte. The parent keeps the
// state (so it survives wizard step changes) and builds the config on save.

import type { ShopifyConnectorConfig } from '../../lib/types';

export const DEFAULT_API_VERSION = '2026-10';

export interface ShopifyFormState {
  storeUrl:           string;
  accessToken:        string;
  apiVersion:         string;
  maxProducts:        number;
  includeUnavailable: boolean;
  includeDrafts:      boolean;
}

/** Form state from a saved connector (or an empty one for a new index). */
export function initShopifyForm(c: Record<string, unknown> = {}): ShopifyFormState {
  return {
    storeUrl:           String(c.store_url ?? ''),
    accessToken:        String(c.access_token ?? ''),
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

/** Error message for the form, or '' when it can be saved. */
export function validateShopifyForm(s: ShopifyFormState): string {
  if (!s.storeUrl.trim()) return 'Store URL is required';
  if (!storeHost(s.storeUrl)) return 'Enter the store address, e.g. mystore.myshopify.com';
  if (s.accessToken.trim() && !/^\d{4}-\d{2}$/.test(s.apiVersion.trim())) return 'API version looks like 2026-10';
  if (!Number.isInteger(s.maxProducts) || s.maxProducts < 0) return 'Max products must be 0 (all) or more';
  return '';
}

/** The connector config to send to the API. */
export function buildShopifyConfig(s: ShopifyFormState): ShopifyConnectorConfig {
  return {
    type:                'shopify',
    store_url:           s.storeUrl.trim(),
    access_token:        s.accessToken.trim(),
    api_version:         s.apiVersion.trim() || DEFAULT_API_VERSION,
    max_products:        s.maxProducts,
    include_unavailable: s.includeUnavailable,
    include_drafts:      s.includeDrafts,
  };
}
