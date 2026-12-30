// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * The components list in the product page designer: every field plus Back, the
 * breadcrumb and the Add to cart button, each marked placed once it sits in a grid cell. A placed component
 * can't be dragged in again; it is moved inside the preview instead.
 */
import { cellOf } from './pdpGrid.js';
import { labelOf } from './pdpDesign.js';
import { PAGE_ITEMS, type PdpDesign } from './pdpTypes.js';

export interface PaletteItem { id: string; label: string; style: string; placed: boolean }

export function paletteItems(design: PdpDesign, labels: Record<string, string> = {}): PaletteItem[] {
  const items = design.fields.map(f => ({ id: f.name, label: labelOf(f, labels), style: f.style }));
  items.push(...PAGE_ITEMS.map(i => ({ id: i.id, label: i.label, style: 'page' })));
  return items.map(i => ({ ...i, placed: !!cellOf(design.rows, i.id) }));
}
