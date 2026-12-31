// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Cart page design, saved on a page (``PageConfig.cart_page``). The page is the
 * shared layout grid (layout/layoutTypes.ts); its boxes hold the cart page's
 * components below. Mirrors backend/src/isp/models/cart_page_design.py.
 */
import type { CustomCss } from '../styles/customCss.js';
import type { LayoutLook, LayoutRow } from '../layout/layoutTypes.js';

export const CART_LINES   = '@cart-lines';
export const CART_SUMMARY = '@cart-summary';
export const CHECKOUT     = '@checkout';
export const CONTINUE     = '@continue';
export const CART_TITLE   = '@cart-title';
export const CART_NOTE    = '@cart-note';
export const CART_BACK    = '@back';
export const CART_CRUMBS  = '@crumbs';

export const CART_COMPONENTS: { id: string; label: string; hint: string }[] = [
  { id: CART_TITLE,   label: 'Title',             hint: 'The page heading, e.g. "Your cart"' },
  { id: CART_LINES,   label: 'Cart items',        hint: 'Each product with its quantity and line total' },
  { id: CART_SUMMARY, label: 'Order summary',     hint: 'Subtotal and item count' },
  { id: CHECKOUT,     label: 'Checkout button',   hint: 'Sends the shopper to payment' },
  { id: CONTINUE,     label: 'Continue shopping', hint: 'Back to the search page' },
  { id: CART_NOTE,    label: 'Notice',            hint: 'Your own text: shipping, returns…' },
  { id: CART_BACK,    label: 'Back link',         hint: '← Back' },
  { id: CART_CRUMBS,  label: 'Breadcrumb',        hint: 'Store › Cart' },
];
export const isCartComponent = (id: string) => CART_COMPONENTS.some(c => c.id === id);
export const cartComponentLabel = (id: string) => CART_COMPONENTS.find(c => c.id === id)?.label ?? id;

/** Texts and switches of the cart page's components. */
export interface CartPageOptions {
  title:          string;
  empty_text:     string;
  checkout_label: string;
  continue_label: string;
  note:           string;
  show_images:    boolean;
  compact:        boolean;
  /** Desktop: the order summary's cell stays on screen while scrolling. */
  sticky_summary: boolean;
}

export interface CartPageDesign {
  rows:        LayoutRow[];
  /** Components' looks, by component id. */
  looks?:      Record<string, LayoutLook>;
  /** Extra CSS for the cart page only, after the page's own (compiled by ISP). */
  custom_css?: CustomCss | null;
  options:     CartPageOptions;
  /** The search page's header and footer. */
  header:      boolean;
  footer:      boolean;
}

export type CartPreset = 'side-summary' | 'stacked';
export const CART_PRESETS: { key: CartPreset; label: string }[] = [
  { key: 'side-summary', label: 'Items + summary' },
  { key: 'stacked',      label: 'Stacked' },
];
