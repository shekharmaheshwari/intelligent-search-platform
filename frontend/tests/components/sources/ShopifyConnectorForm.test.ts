// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import { render, fireEvent, screen } from '@testing-library/svelte';
import ShopifyConnectorForm from '../../../src/components/sources/ShopifyConnectorForm.svelte';
import {
  initShopifyForm, validateShopifyForm, buildShopifyConfig, storeHost,
} from '../../../src/components/sources/ShopifyConnectorForm.helpers';

describe('Shopify connector helpers', () => {
  it('works out the store host like the backend', () => {
    expect(storeHost('demo')).toBe('demo.myshopify.com');
    expect(storeHost(' demo.myshopify.com ')).toBe('demo.myshopify.com');
    expect(storeHost('https://Shop.Example.com/collections/all')).toBe('shop.example.com');
    expect(storeHost('')).toBe('');
    expect(storeHost('https://')).toBe('');
  });

  it('round-trips a saved connector', () => {
    const saved = {
      type: 'shopify', store_url: 'demo.myshopify.com', access_token: 'shpat_x', api_version: '2026-07',
      max_products: 500, include_unavailable: false, include_drafts: true,
    };
    expect(buildShopifyConfig(initShopifyForm(saved))).toEqual(saved);
  });

  it('defaults a new form to the public catalogue, all products, sold-out included', () => {
    const s = initShopifyForm();
    expect(s).toMatchObject({ accessToken: '', maxProducts: 0, includeUnavailable: true, includeDrafts: false,
                              apiVersion: '2026-10' });
  });

  it('validates', () => {
    const s = initShopifyForm();
    expect(validateShopifyForm(s)).toBe('Store URL is required');
    s.storeUrl = 'https://';
    expect(validateShopifyForm(s)).toMatch(/store address/);
    s.storeUrl = 'demo';
    expect(validateShopifyForm(s)).toBe('');
    s.accessToken = 'shpat_x'; s.apiVersion = 'latest';
    expect(validateShopifyForm(s)).toMatch(/API version/);
    s.apiVersion = '2026-10'; s.maxProducts = -1;
    expect(validateShopifyForm(s)).toMatch(/Max products/);
  });
});

describe('ShopifyConnectorForm', () => {
  it('shows Admin API settings only once a token is entered, and hides the token', async () => {
    render(ShopifyConnectorForm, { props: { state: initShopifyForm({ store_url: 'demo' }) } });
    expect(screen.getByText(/demo\.myshopify\.com\/products\.json/)).toBeTruthy();
    expect(screen.queryByText(/API version/)).toBeNull();

    const token = screen.getByPlaceholderText('shpat_…') as HTMLInputElement;
    expect(token.type).toBe('password');
    await fireEvent.input(token, { target: { value: 'shpat_abc' } });
    expect(screen.getByText(/API version/)).toBeTruthy();
    expect(screen.getByText(/Include draft and archived/)).toBeTruthy();
    expect(screen.getByText(/with the Admin API/)).toBeTruthy();

    await fireEvent.click(screen.getByRole('button', { name: 'Show token' }));
    expect((screen.getByPlaceholderText('shpat_…') as HTMLInputElement).type).toBe('text');
  });
});
