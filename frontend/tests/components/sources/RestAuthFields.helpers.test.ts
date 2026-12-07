// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import { withAuthDefaults, parseKeyValueJson, validateAuth } from '../../../src/components/sources/RestAuthFields.helpers';

describe('withAuthDefaults', () => {
  it('fills backend defaults and keeps saved values', () => {
    const a = withAuthDefaults({ type: 'oauth2', token_url: 'https://t' });
    expect(a.type).toBe('oauth2');
    expect(a.token_url).toBe('https://t');
    expect(a.token_field).toBe('access_token');
    expect(a.header_name).toBe('Authorization');
  });
  it('treats null as no auth', () => {
    expect(withAuthDefaults(null).type).toBe('none');
  });
});

describe('parseKeyValueJson', () => {
  it('returns {} for empty text', () => expect(parseKeyValueJson('  ')).toEqual({ value: {} }));
  it('stringifies values', () => expect(parseKeyValueJson('{"a":1}').value).toEqual({ a: '1' }));
  it('rejects arrays and bad JSON', () => {
    expect(parseKeyValueJson('[1]').error).toBeTruthy();
    expect(parseKeyValueJson('{').error).toBeTruthy();
  });
});

describe('validateAuth', () => {
  it('passes none', () => expect(validateAuth(withAuthDefaults())).toBe(''));
  it('needs a key value for API key', () =>
    expect(validateAuth(withAuthDefaults({ type: 'api_key' }))).toMatch(/key value/));
  it('needs a token URL for OAuth 2.0', () =>
    expect(validateAuth(withAuthDefaults({ type: 'oauth2' }))).toMatch(/token URL/));
  it('needs a username for the password grant', () =>
    expect(validateAuth(withAuthDefaults({ type: 'oauth2', token_url: 'https://t', grant_type: 'password' }))).toMatch(/username/));
});
