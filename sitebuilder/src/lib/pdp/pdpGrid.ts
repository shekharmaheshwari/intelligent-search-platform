// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Product page grid: the shared layout grid (layout/layoutGrid.ts) plus the
 * product page's presets and its Back/breadcrumb row.
 */
import { box, cell, cleanRows as cleanLayoutRows, placed } from '../layout/layoutGrid.js';
import { BACK_ITEM, CART_ITEM, CRUMBS_ITEM, GRID, isPageItem, type PdpPlacement, type PdpPreset, type PdpRow, type PdpStyle } from './pdpTypes.js';

export {
  evenWidths, placed, cellOf, removeItem, placeItem, shiftItem, addRow, removeRow, moveRow,
  setCells, setBoxes, setWidth, setLook, setAlign, setBoxed,
} from '../layout/layoutGrid.js';

type Part = 'media' | 'head' | 'buy' | 'body';
const part = (id: string, style: PdpStyle | undefined): Part | 'nav' =>
  id === BACK_ITEM || id === CRUMBS_ITEM ? 'nav' :
  id === CART_ITEM || style === 'price' || style === 'stock' || style === 'link' ? 'buy'
  : style === 'gallery' ? 'media'
  : style === 'richtext' || style === 'spec' ? 'body'
  : 'head';

/** A ready-made grid holding the given items, grouped by what they are. */
export function presetRows(preset: PdpPreset, items: string[], fields: PdpPlacement[]): PdpRow[] {
  const styleOf = new Map(fields.map(f => [f.name, f.style]));
  const of = (p: Part) => items.filter(id => part(id, styleOf.get(id)) === p);
  const [media, head, buy, body] = [of('media'), of('head'), of('buy'), of('body')];
  return [...navRow(items), ...presetBody(preset, media, head, buy, body)];
}

/** Back on the left and the breadcrumb on the right, when the items include them. */
function navRow(items: string[]): PdpRow[] {
  const back = items.includes(BACK_ITEM), crumbs = items.includes(CRUMBS_ITEM);
  if (back && crumbs) return [{ cells: [cell(50, box([BACK_ITEM])), cell(50, box([CRUMBS_ITEM], false, 'end'))] }];
  return back || crumbs ? [{ cells: [cell(100, box([back ? BACK_ITEM : CRUMBS_ITEM]))] }] : [];
}

function presetBody(preset: PdpPreset, media: string[], head: string[], buy: string[], body: string[]): PdpRow[] {
  switch (preset) {
    case 'image-right':  return [{ cells: [cell(50, box([...head, ...buy])), cell(50, box(media))] }, { cells: [cell(100, box(body))] }];
    case 'stacked':      return [{ cells: [cell(100, box(media))] }, { cells: [cell(100, box([...head, ...buy]))] }, { cells: [cell(100, box(body))] }];
    case 'three-column': return [{ cells: [cell(40, box(media)), cell(35, box([...head, ...body])), cell(25, box(buy, true))] }];
    default:             return [{ cells: [cell(50, box(media)), cell(50, box([...head, ...buy]))] }, { cells: [cell(100, box(body))] }];
  }
}

/**
 * A design saved before Back and the breadcrumb were components (breadcrumb on)
 * gets them as its first row, so it looks as it did.
 */
export function withNavRow(rows: PdpRow[], breadcrumb: boolean): PdpRow[] {
  if (!breadcrumb || placed(rows).some(id => id === BACK_ITEM || id === CRUMBS_ITEM)) return rows;
  return [...navRow([BACK_ITEM, CRUMBS_ITEM]), ...rows].slice(0, GRID.maxRows);
}

/** Rows that are valid for the given ids: unknown and repeated items dropped, widths fixed. */
export function cleanRows(rows: PdpRow[] | undefined, known: Set<string>): PdpRow[] {
  return cleanLayoutRows(rows, id => known.has(id) || isPageItem(id));
}
