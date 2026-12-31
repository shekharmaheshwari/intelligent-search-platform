// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Cart page designer actions: edit the cart design in the page config. */
import { get } from 'svelte/store';
import { config } from '../stores/builderStore.js';
import { placeItem, removeItem, setLook, setWidth } from '../layout/layoutGrid.js';
import { setItemLook, type LookDevice } from '../layout/layoutLook.js';
import { cartLookTarget, cartPageDesign } from './cartPageStore.js';
import { isCartComponent, type CartPageDesign, type CartPageOptions } from './cartTypes.js';
import { cleanOptions } from './cartDesign.js';
import type { LayoutEdit, LayoutLook, LayoutRow, LookRef } from '../layout/layoutTypes.js';

export function patchCartDesign(patch: Partial<CartPageDesign>): void {
  const next = { ...get(cartPageDesign), ...patch };
  config.update(c => ({ ...c, cart_page: next }));
}

export const setCartRows = (rows: LayoutRow[]) => patchCartDesign({ rows });

export function setCartOptions(patch: Partial<CartPageOptions>): void {
  patchCartDesign({ options: cleanOptions({ ...get(cartPageDesign).options, ...patch }) });
}

/** Apply a drag or ⚙ made in the cart preview. */
export function applyCartEdit(edit: LayoutEdit): void {
  const rows = get(cartPageDesign).rows;
  if (edit.kind === 'place' && isCartComponent(edit.id)) setCartRows(placeItem(rows, edit.id, edit.to, edit.before));
  else if (edit.kind === 'remove' && typeof edit.id === 'string') setCartRows(removeItem(rows, edit.id));
  else if (edit.kind === 'settings' && edit.target) cartLookTarget.set(edit.target);
  else if (edit.kind === 'width') setCartRows(setWidth(rows, edit.row, edit.cell, edit.width));
}

/** Change the look of what a ⚙ opened. */
export function setCartLookFor(target: LookRef, patch: Partial<LayoutLook>, device: LookDevice = 'desktop'): void {
  const d = get(cartPageDesign);
  if (target.kind === 'item') patchCartDesign({ looks: setItemLook(d.looks, target.id, patch, device) });
  else setCartRows(setLook(d.rows, target.row, target.kind === 'cell' ? target.cell : null, patch, device));
}

/** Back to the default layout and texts (keeps the CSS). */
export function resetCartDesign(fresh: CartPageDesign): void {
  patchCartDesign({ rows: fresh.rows, options: fresh.options, looks: {} });
}
