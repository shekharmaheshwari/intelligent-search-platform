// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import type { RestAuthConfig } from '../../lib/types';

/** Fill every RestAuthConfig field with the backend defaults, keeping given values. */
export function withAuthDefaults(a: Partial<RestAuthConfig> | null | undefined = {}): RestAuthConfig {
  return {
    type: 'none',
    key_name: 'X-API-Key', key_value: '', key_in: 'header',
    token_url: '', grant_type: 'client_credentials',
    client_id: '', client_secret: '', username: '', password: '', refresh_token: '',
    scope: '', audience: '', client_auth: 'body', body_format: 'form',
    extra_params: {}, token_headers: {},
    token_field: 'access_token', token_prefix: 'Bearer', header_name: 'Authorization',
    ...(a ?? {}),
  };
}

/** Parse an optional JSON object of string values; empty text is an empty object. */
export function parseKeyValueJson(raw: string): { value: Record<string, string>; error?: string } {
  if (!raw.trim()) return { value: {} };
  try {
    const v = JSON.parse(raw);
    if (!v || typeof v !== 'object' || Array.isArray(v)) return { value: {}, error: 'must be a JSON object' };
    return { value: Object.fromEntries(Object.entries(v).map(([k, x]) => [k, String(x)])) };
  } catch {
    return { value: {}, error: 'invalid JSON' };
  }
}

/** Check the fields the backend needs before a fetch can succeed; '' when OK. */
export function validateAuth(a: RestAuthConfig): string {
  if (a.type === 'api_key' && (!a.key_name?.trim() || !a.key_value?.trim()))
    return 'API key needs a key name and a key value';
  if (a.type === 'oauth2') {
    if (!a.token_url?.trim()) return 'OAuth 2.0 needs a token URL';
    if (a.grant_type === 'password' && !a.username?.trim()) return 'Password grant needs a username';
    if (a.grant_type === 'refresh_token' && !a.refresh_token?.trim()) return 'Refresh token grant needs a refresh token';
  }
  return '';
}
