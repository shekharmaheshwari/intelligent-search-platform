import { describe, expect, it } from 'vitest';
import { PROVIDERS, providerById, startProvider } from '../../../src/lib/services/payments/providers';

describe('payment providers', () => {
  it('lists Stripe as available and the rest as planned', () => {
    expect(PROVIDERS.filter(p => p.available).map(p => p.id)).toEqual(['stripe']);
    expect(PROVIDERS.map(p => p.id)).toEqual(['stripe', 'upi', 'shopify']);
  });

  it('falls back to Stripe for unknown ids', () => {
    expect(providerById('upi').name).toBe('UPI');
    expect(providerById('nope').id).toBe('stripe');
  });

  it('opens the tab of the connected provider', () => {
    expect(startProvider([])).toBe('stripe');
    expect(startProvider(['stripe'])).toBe('stripe');
    expect(startProvider(['upi'])).toBe('stripe');      // planned providers cannot be connected yet
  });
});
