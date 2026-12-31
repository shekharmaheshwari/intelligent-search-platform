// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Payment providers shown as tabs on the Payments page. Which one a store uses
 * depends on where it sells (UPI in India, Stripe in many countries, ...).
 * Adding a provider: add it here, add its form component, and register its
 * adapter in the backend (services/infra/payments).
 */
export type ProviderId = 'stripe' | 'upi' | 'shopify';

export interface PaymentProvider {
  id: ProviderId;
  name: string;
  regions: string;          // where shoppers can pay with it, in plain words
  methods: string;          // what shoppers pay with
  available: boolean;       // false: shown as planned, cannot be connected yet
}

export const PROVIDERS: PaymentProvider[] = [
  { id: 'stripe',  name: 'Stripe',           regions: 'US, Canada, UK, EU, Australia, Japan, Singapore and more', methods: 'Cards, Apple Pay, Google Pay, bank debits', available: true },
  { id: 'upi',     name: 'UPI',              regions: 'India',                                                    methods: 'UPI apps (Google Pay, PhonePe, Paytm, BHIM)', available: false },
  { id: 'shopify', name: 'Shopify Payments', regions: 'Countries where Shopify Payments runs',                    methods: 'Shopify checkout',                           available: false },
];

export const DEFAULT_PROVIDER: ProviderId = 'stripe';

export const providerById = (id: string | null | undefined): PaymentProvider =>
  PROVIDERS.find(p => p.id === id) ?? PROVIDERS.find(p => p.id === DEFAULT_PROVIDER)!;

/** The provider tab to open first: the one the store is connected with, else the default. */
export function startProvider(connectedProviders: string[]): ProviderId {
  const hit = PROVIDERS.find(p => p.available && connectedProviders.includes(p.id));
  return hit?.id ?? DEFAULT_PROVIDER;
}
