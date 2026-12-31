import { describe, expect, it } from 'vitest';
import { render } from '@testing-library/svelte';
import Receipt from '../src/components/Receipt.svelte';
import type { Order } from '../src/lib/orders.types';

const order: Order = {
  id: 'ORD-1', store_id: 's1', connection_id: 'c', page_id: 'p', currency: 'USD', prices_include_tax: false,
  items_amount: 2000, discount: 0, tax_included: 0, tax_added: 160, shipping: 500, total: 2660, provider_total: 2660,
  payment_status: 'paid', attempt_status: 'completed', needs_review: false, review_reason: '', late_payment: false,
  created_at: '2026-12-30T10:00:00Z', provider_payment_id: 'pi_1',
  lines: [{ line_id: 'l1', index_id: 'i', doc_id: 'd1', title: 'Blue shirt', quantity: 2, unit_price: 1000 }],
};

describe('Receipt', () => {
  it('lists the lines, totals and payment reference', () => {
    const { container } = render(Receipt, { order, storeName: 'Default store' });
    const text = container.textContent || '';
    expect(text).toContain('Default store');
    expect(text).toContain('Order ORD-1');
    expect(text).toContain('Blue shirt');
    expect(text).toMatch(/\$26\.60/);
    expect(text).toContain('Payment reference pi_1');
    expect(text).toContain('Total paid');
    expect(text).not.toContain('NOT PAID');
  });

  it('prints an unpaid order as a summary, not a receipt', () => {
    const { container } = render(Receipt, { order: { ...order, payment_status: 'authorized' } });
    const text = container.textContent || '';
    expect(text).toContain('Order summary · NOT PAID');
    expect(text).toContain('Total due');
    expect(text).not.toMatch(/Receipt ·/);
  });
});
