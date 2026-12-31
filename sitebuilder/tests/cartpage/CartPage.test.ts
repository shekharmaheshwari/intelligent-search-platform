// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/svelte';
import CartPage from '../../src/components/renderer/cart/CartPage.svelte';
import { defaultCartDesign } from '../../src/lib/cartpage/cartDesign';
import { sampleCart } from '../../src/lib/cartpage/sampleCart';
import { checkoutOff } from '../../src/lib/cartpage/checkoutView';

const ready = { ready: true, reason: '', busy: false, error: '' };

describe('cart page', () => {
  it('shows the lines, the subtotal and a working Checkout button', async () => {
    const onCheckout = vi.fn();
    render(CartPage, { design: defaultCartDesign(), cart: sampleCart(), checkout: ready, onCheckout });
    expect(screen.getByText('Sample product')).toBeTruthy();
    expect(screen.getByText('$74.99')).toBeTruthy();
    await fireEvent.click(screen.getByRole('button', { name: 'Checkout' }));
    expect(onCheckout).toHaveBeenCalled();
  });

  it('reports quantity changes and removals', async () => {
    const onQuantity = vi.fn(), onRemove = vi.fn();
    render(CartPage, { design: defaultCartDesign(), cart: sampleCart(), checkout: ready, onQuantity, onRemove });
    await fireEvent.click(screen.getAllByRole('button', { name: 'Increase' })[0]);
    expect(onQuantity.mock.calls[0][1]).toBe(2);
    await fireEvent.click(screen.getAllByRole('button', { name: 'Remove' })[0]);
    expect(onRemove).toHaveBeenCalled();
  });

  it('turns Checkout off, with the reason, when no payment system is set up', () => {
    render(CartPage, { design: defaultCartDesign(), cart: sampleCart(), checkout: checkoutOff() });
    expect((screen.getByRole('button', { name: 'Checkout' }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByText(/isn’t set up/)).toBeTruthy();
  });

  it('shows the empty message and no usable Checkout for an empty cart', () => {
    render(CartPage, { design: defaultCartDesign(), cart: { ...sampleCart(), items: [], item_count: 0, subtotal_cents: 0 }, checkout: ready });
    expect(screen.getByText('Your cart is empty.')).toBeTruthy();
    expect((screen.getByRole('button', { name: 'Checkout' }) as HTMLButtonElement).disabled).toBe(true);
  });
});
