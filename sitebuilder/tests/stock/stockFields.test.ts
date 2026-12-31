// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from 'vitest';
import { readStock } from '../../src/lib/helpers/stockFields.js';
import { inStock } from '../../src/lib/helpers/itemHelper.js';

describe('readStock', () => {
  it('reads yes/no, counts and words, in that order', () => {
    expect(readStock({ in_stock: false, stock: 9 })).toEqual({ available: false, quantity: null });
    expect(readStock({ stock: 46, availabilityStatus: 'In Stock' })).toEqual({ available: true, quantity: 46 });
    expect(readStock({ stock: 0 })).toEqual({ available: false, quantity: 0 });
    expect(readStock({ availabilityStatus: 'Out of Stock' }).available).toBe(false);
    expect(readStock({ availabilityStatus: 'Low Stock' }).available).toBe(true);
  });
  it('falls back to metadata and is unknown otherwise', () => {
    expect(readStock({ metadata: '{"stock": 3}' })).toEqual({ available: true, quantity: 3 });
    expect(readStock({ title: 'x' })).toEqual({ available: null, quantity: null });
  });
  it('the card shows unknown as in stock and a zero count as out', () => {
    expect(inStock({ title: 'x' })).toBe(true);
    expect(inStock({ stock: 0 })).toBe(false);
  });
});
