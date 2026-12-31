// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Cart page design rules: pure functions, no stores or I/O. */
import type { PageConfig } from '../types.js';
import { box, cell, cleanRows, placeItem, addRow } from '../layout/layoutGrid.js';
import { cleanLooks } from '../layout/layoutLook.js';
import type { LayoutRow } from '../layout/layoutTypes.js';
import {
  CART_BACK, CART_CRUMBS, CART_LINES, CART_NOTE, CART_SUMMARY, CART_TITLE, CHECKOUT, CONTINUE, isCartComponent,
  type CartPageDesign, type CartPageOptions, type CartPreset,
} from './cartTypes.js';

export const LIMITS = { title: 80, empty_text: 200, checkout_label: 40, continue_label: 40, note: 600 } as const;

export function defaultOptions(): CartPageOptions {
  return {
    title: 'Your cart', empty_text: 'Your cart is empty.', checkout_label: 'Checkout',
    continue_label: 'Continue shopping', note: '', show_images: true, compact: false, sticky_summary: true,
  };
}

/** A ready-made cart page grid. */
export function presetRows(preset: CartPreset): LayoutRow[] {
  const nav: LayoutRow = { cells: [cell(50, box([CART_BACK])), cell(50, box([CART_CRUMBS], false, 'end'))] };
  const title: LayoutRow = { cells: [cell(100, box([CART_TITLE]))] };
  if (preset === 'stacked') {
    return [nav, title, { cells: [cell(100, box([CART_LINES]))] },
            { cells: [cell(100, box([CART_SUMMARY, CHECKOUT, CONTINUE], true))] }];
  }
  return [nav, title, { cells: [cell(65, box([CART_LINES])), cell(35, box([CART_SUMMARY, CHECKOUT, CONTINUE], true), box([CART_NOTE]))] }];
}

export function defaultCartDesign(): CartPageDesign {
  return { rows: presetRows('side-summary'), options: defaultOptions(), header: true, footer: true };
}

const text = (v: unknown, max: number, fallback: string) => (typeof v === 'string' ? v.slice(0, max) : fallback);

/** Saved options with defaults filled in and texts cut to their limits. */
export function cleanOptions(raw: Partial<CartPageOptions> | undefined): CartPageOptions {
  const d = defaultOptions(), r = raw ?? {};
  return {
    title:          text(r.title, LIMITS.title, d.title),
    empty_text:     text(r.empty_text, LIMITS.empty_text, d.empty_text),
    checkout_label: text(r.checkout_label, LIMITS.checkout_label, d.checkout_label) || d.checkout_label,
    continue_label: text(r.continue_label, LIMITS.continue_label, d.continue_label) || d.continue_label,
    note:           text(r.note, LIMITS.note, d.note),
    show_images:    typeof r.show_images === 'boolean' ? r.show_images : d.show_images,
    compact:        typeof r.compact === 'boolean' ? r.compact : d.compact,
    sticky_summary: typeof r.sticky_summary === 'boolean' ? r.sticky_summary : d.sticky_summary,
  };
}

/** The page's cart design: the saved one cleaned, or the default layout. */
export function cartDesignOf(config: Pick<PageConfig, 'cart_page'>): CartPageDesign {
  const saved = config.cart_page;
  if (!saved) return defaultCartDesign();
  const design: CartPageDesign = {
    rows: cleanRows(saved.rows, isCartComponent),
    options: cleanOptions(saved.options),
    header: saved.header !== false,
    footer: saved.footer !== false,
    custom_css: saved.custom_css ?? null,
  };
  const looks = cleanLooks(saved.looks, isCartComponent);
  return Object.keys(looks).length ? { ...design, looks } : design;
}

/** Show a component at the end of the last box of the last row (adding a row if there is none). */
export function showComponent(rows: LayoutRow[], id: string): LayoutRow[] {
  const grid = rows.length ? rows : addRow(rows);
  const row = grid.length - 1;
  const c = grid[row].cells.length - 1;
  return placeItem(grid, id, { row, cell: c, box: grid[row].cells[c].boxes.length - 1 });
}
