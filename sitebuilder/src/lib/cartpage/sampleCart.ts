// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** A made-up cart for the builder preview, so the cart page can be designed before anything is in a cart. */
import type { Cart } from '../cart/cartRepository.js';

export function sampleCart(currency = 'USD'): Cart {
  const line = (n: number, title: string, price: number, quantity: number) => ({
    index_id: 'sample', doc_id: `sample-${n}`, page_id: '', quantity, title, image: '', url: '',
    unit_price_cents: price, line_total_cents: price * quantity,
  });
  const items = [line(1, 'Sample product', 4999, 1), line(2, 'Another product', 1250, 2)];
  return {
    id: 'sample', currency, items,
    item_count: items.reduce((s, l) => s + l.quantity, 0),
    subtotal_cents: items.reduce((s, l) => s + l.line_total_cents, 0),
  };
}
