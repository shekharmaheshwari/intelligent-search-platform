// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * What a grid cell draws, from its items: neighbouring image fields become one
 * gallery, neighbouring spec rows one table, the cart item the button, Back and the breadcrumb
 * their links, and any
 * other field its own view. Fields the product has no value for are left out
 * (or, in the builder, kept as placeholders so they can still be moved).
 */
import { BACK_ITEM, CART_ITEM, CRUMBS_ITEM, type PdpPlacement } from './pdpTypes.js';
import { hasValue, images } from './pdpValues.js';

export type Block =
  | { kind: 'gallery'; ids: string[]; urls: string[] }
  | { kind: 'specs'; ids: string[] }
  | { kind: 'field'; id: string }
  | { kind: 'cart' }
  | { kind: 'back' }
  | { kind: 'crumbs' }
  | { kind: 'missing'; id: string };

export function cellBlocks(
  items: string[], fields: Map<string, PdpPlacement>, product: Record<string, unknown>,
  opts: { cart: boolean; placeholders: boolean },
): Block[] {
  const out: Block[] = [];
  for (const id of items) {
    // The page's Add to cart feature is off: hidden on the store, a placeholder while designing.
    if (id === CART_ITEM) { if (opts.cart) out.push({ kind: 'cart' }); else if (opts.placeholders) out.push({ kind: 'missing', id }); continue; }
    if (id === BACK_ITEM) { out.push({ kind: 'back' }); continue; }
    if (id === CRUMBS_ITEM) { out.push({ kind: 'crumbs' }); continue; }
    const f = fields.get(id);
    if (!f) continue;
    const urls = f.style === 'gallery' ? images(product[id]) : [];
    const shown = f.style === 'gallery' ? urls.length > 0 : hasValue(product[id]);
    if (!shown) { if (opts.placeholders) out.push({ kind: 'missing', id }); continue; }
    const last = out[out.length - 1];
    if (f.style === 'gallery') {
      if (last?.kind === 'gallery') { last.ids.push(id); last.urls.push(...urls); } else out.push({ kind: 'gallery', ids: [id], urls });
    } else if (f.style === 'spec') {
      if (last?.kind === 'specs') last.ids.push(id); else out.push({ kind: 'specs', ids: [id] });
    } else {
      out.push({ kind: 'field', id });
    }
  }
  return out;
}
