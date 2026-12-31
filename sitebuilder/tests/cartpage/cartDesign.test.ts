// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { cartDesignOf, cleanOptions, defaultCartDesign, presetRows, showComponent } from '../../src/lib/cartpage/cartDesign';
import { CART_LINES, CART_NOTE, CART_SUMMARY, CHECKOUT } from '../../src/lib/cartpage/cartTypes';
import { placed } from '../../src/lib/layout/layoutGrid';
import { cartHrefFromPath, cartHref } from '../../src/lib/cartpage/cartLinks';

describe('cart page design', () => {
  it('starts with items next to the summary and checkout', () => {
    const d = defaultCartDesign();
    const ids = placed(d.rows);
    expect(ids).toEqual(expect.arrayContaining([CART_LINES, CART_SUMMARY, CHECKOUT]));
    expect(d.options.checkout_label).toBe('Checkout');
  });

  it('uses the default layout when none is saved', () => {
    expect(cartDesignOf({ cart_page: null })).toEqual(defaultCartDesign());
  });

  it('drops unknown components and looks from a saved design', () => {
    const d = cartDesignOf({ cart_page: {
      rows: [{ cells: [{ width: 100, boxes: [{ items: [CART_LINES, '@evil', 'price'], boxed: false }] }] }],
      looks: { [CART_LINES]: { pad: 8 }, price: { pad: 4 } }, options: {} as any, header: false, footer: true,
    } });
    expect(placed(d.rows)).toEqual([CART_LINES]);
    expect(Object.keys(d.looks ?? {})).toEqual([CART_LINES]);
    expect(d.header).toBe(false);
  });

  it('cuts texts to their limits and keeps labels non-empty', () => {
    const o = cleanOptions({ title: 'x'.repeat(500), checkout_label: '', compact: true });
    expect(o.title).toHaveLength(80);
    expect(o.checkout_label).toBe('Checkout');
    expect(o.compact).toBe(true);
  });

  it('adds a component to the last box', () => {
    const rows = showComponent(presetRows('stacked'), CART_NOTE);
    expect(placed(rows).at(-1)).toBe(CART_NOTE);
  });

  it('links to the cart page of the page a path is on', () => {
    expect(cartHrefFromPath('/p/shop/product')).toBe('/p/shop/cart');
    expect(cartHrefFromPath('/p/shop')).toBe('/p/shop/cart');
    expect(cartHrefFromPath('/preview')).toBe('');
    expect(cartHref('a b')).toBe('/p/a%20b/cart');
  });
});
