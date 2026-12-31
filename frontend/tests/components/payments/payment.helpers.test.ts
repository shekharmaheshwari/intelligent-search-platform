// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import { formFrom, validate, bodyOf, webhookUrl, needsWebhookSecret }
  from '../../../src/lib/services/payments/payment.helpers';
import type { PaymentConnection } from '../../../src/lib/services/payments/payment.types';

const saved: PaymentConnection = {
  id: 'c1', store_id: 's1', provider: 'stripe', name: 'Stripe', mode: 'test', active: true,
  settings: { tax_mode: 'provider', shipping_mode: 'fixed', fixed_shipping: 499, shipping_rate_ids: [],
              shipping_countries: ['US'], stock_policy: 'block', default_currency: 'USD' },
  secret_key_saved: true, webhook_secret_saved: true, webhook_path: '/v1/payments/webhook/c1',
};

describe('payment form', () => {
  it('starts with tax and shipping unchosen and never pre-fills keys', () => {
    const blank = formFrom();
    expect([blank.taxMode, blank.shippingMode]).toEqual(['', '']);
    expect(blank.currency).toBe('USD');
    const f = formFrom(saved);
    expect([f.secretKey, f.webhookSecret]).toEqual(['', '']);
    expect(f.fixedShipping).toBe('4.99');
  });

  it('requires explicit tax/shipping and both keys on a new connection', () => {
    const errs = validate(formFrom());
    expect(errs).toContain('Choose how tax is handled');
    expect(errs).toContain('Choose how shipping is handled');
    expect(errs).toContain('Add the secret key');
  });

  it('lets the webhook secret wait until the webhook URL exists, and flags it until saved', () => {
    const f = { ...formFrom(), taxMode: 'none' as const, shippingMode: 'none' as const, secretKey: 'sk_test_x' };
    expect(validate(f)).toEqual([]);
    expect(needsWebhookSecret({ ...saved, webhook_secret_saved: false })).toBe(true);
    expect(needsWebhookSecret(saved)).toBe(false);
  });

  it('keeps saved keys when the fields are empty, and rejects a live key in test mode', () => {
    expect(validate(formFrom(saved), saved)).toEqual([]);
    expect(validate({ ...formFrom(saved), secretKey: 'sk_live_x' }, saved)).toContain('This is not a test key');
    expect(bodyOf(formFrom(saved), 's1').secrets).toEqual({ secret_key: null, webhook_secret: null });
  });

  it('requires a default currency', () => {
    expect(validate({ ...formFrom(saved), currency: '' }, saved).join()).toMatch(/default currency/);
  });

  it('checks shipping details the backend needs', () => {
    const f = { ...formFrom(saved), shippingMode: 'provider' as const, countries: '' };
    const errs = validate(f, saved);
    expect(errs).toContain('Add at least one Stripe shipping rate id (shr_…)');
    expect(errs).toContain('List the countries you ship to');
  });

  it('builds the body in minor units of the currency', () => {
    const b = bodyOf({ ...formFrom(saved), fixedShipping: '500', currency: 'jpy', countries: 'jp' }, 's1');
    expect(b.settings).toMatchObject({ fixed_shipping: 500, default_currency: 'JPY', shipping_countries: ['JP'] });
    expect(bodyOf(formFrom(saved), 's1').settings.fixed_shipping).toBe(499);
  });

  it('turns the webhook path into a full URL', () => {
    expect(webhookUrl('https://api.shop.test/v1', saved.webhook_path)).toBe('https://api.shop.test/v1/payments/webhook/c1');
  });
});
