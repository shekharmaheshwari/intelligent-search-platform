// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import { ordersAppUrl, siteBuilderUrl } from '../../../src/components/sources/SourcesSidebar.helpers';

describe('siteBuilderUrl', () => {
  const base = 'http://localhost:4321/builder';

  it('opens the plain builder with no index or login', () => {
    expect(siteBuilderUrl(base, null, null)).toBe('http://localhost:4321/builder');
  });

  it('pre-selects the current index', () => {
    expect(siteBuilderUrl(base, 'abc123def456', null)).toBe('http://localhost:4321/builder?index=abc123def456');
  });

  it('hands the login over in the fragment, never the query string', () => {
    const url = new URL(siteBuilderUrl(base, 'abc123def456', 'a.b.c'));
    expect(url.searchParams.get('isp_token')).toBeNull();
    expect(new URLSearchParams(url.hash.slice(1)).get('isp_token')).toBe('a.b.c');
    expect(url.searchParams.get('index')).toBe('abc123def456');
  });

  it('encodes unusual characters safely', () => {
    const url = new URL(siteBuilderUrl('https://shop.example.com/sitebuilder/builder', 'id&x=1', 'tok+/=='));
    expect(url.searchParams.get('index')).toBe('id&x=1');
    expect(new URLSearchParams(url.hash.slice(1)).get('isp_token')).toBe('tok+/==');
    expect(url.pathname).toBe('/sitebuilder/builder');
  });
});

describe('ordersAppUrl', () => {
  it('opens the Orders app with the login in the fragment', () => {
    expect(ordersAppUrl('http://localhost:4323/', null)).toBe('http://localhost:4323/');
    const url = new URL(ordersAppUrl('http://localhost:4323/', 'a.b.c'));
    expect(url.search).toBe('');
    expect(new URLSearchParams(url.hash.slice(1)).get('isp_token')).toBe('a.b.c');
  });
});
