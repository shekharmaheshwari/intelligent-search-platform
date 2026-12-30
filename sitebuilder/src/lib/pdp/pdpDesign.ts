// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Product page design rules: pure functions, no stores or I/O.
 *
 * The fields come from ISP (the index's PDP tab). A design gives each a style
 * and label, and places it in a cell of the grid (pdpGrid.ts). Fields ISP no
 * longer returns are dropped; fields ISP starts returning are added but not
 * placed, except on a new design, which starts with every field laid out.
 */
import type { PageConfig } from '../types.js';
import { BACK_ITEM, CART_ITEM, CRUMBS_ITEM, type PdpDesign, type PdpLook, type PdpPlacement, type PdpRow, type PdpSourceField, type PdpStyle } from './pdpTypes.js';
import { addRow, cleanRows, placeItem, presetRows, withNavRow } from './pdpGrid.js';
import { cleanLooks } from './pdpLook.js';
import { isPageItem } from './pdpTypes.js';

/** Everything a new design lays out: the fields and the page items. */
const everything = (fields: PdpPlacement[]) => [BACK_ITEM, CRUMBS_ITEM, ...fields.map(f => f.name), CART_ITEM];

/** Looks are only kept on a design that has some. */
function withLooks(d: PdpDesign, looks: Record<string, PdpLook>): PdpDesign {
  const { looks: _old, ...rest } = d;
  return Object.keys(looks).length ? { ...rest, looks } : rest;
}

export function defaultDesign(): PdpDesign {
  return { enabled: false, fields: [], rows: [], breadcrumb: false, sticky_cart: false, header: true, footer: true };
}

const has = (name: string, ...words: string[]) => words.some(w => name === w || name.endsWith(`_${w}`) || name.startsWith(`${w}_`));

/** How a field starts, guessed from its name and type. */
export function guessStyle(f: PdpSourceField): PdpStyle {
  const n = f.name.toLowerCase();
  if (has(n, 'image', 'images', 'photo', 'photos', 'thumbnail', 'img')) return 'gallery';
  if (has(n, 'brand', 'vendor', 'manufacturer'))                          return 'badge';
  if (has(n, 'title', 'name'))                                            return 'heading';
  if (has(n, 'rating', 'subtitle'))                                       return 'text';
  if (has(n, 'price'))                                                    return 'price';
  if (has(n, 'stock', 'available', 'availability'))                       return 'stock';
  if (has(n, 'url', 'link'))                                              return 'link';
  if (has(n, 'description', 'content', 'body', 'summary'))                return 'richtext';
  if (f.type === 'list')                                                  return 'list';
  return 'spec';
}

/**
 * The design lined up with what ISP returns now: known fields keep their style
 * and place, new ones are added unplaced, removed ones leave the grid. A new
 * design lays every field out (image left, details below).
 */
export function mergeDesign(design: PdpDesign, available: PdpSourceField[]): PdpDesign {
  const names = new Set(available.map(f => f.name));
  const kept = design.fields.filter(p => names.has(p.name));
  const known = new Set(kept.map(p => p.name));
  const added = available.filter(f => !known.has(f.name)).map(f => ({ name: f.name, style: guessStyle(f), label: '' }));
  const fields = [...kept, ...added];
  // No grid yet (a new design, or one saved before the grid): lay everything out.
  const rows = design.fields.length === 0 || !design.rows?.length
    ? presetRows('image-left', everything(fields), fields)
    : withNavRow(cleanRows(design.rows, names), design.breadcrumb);
  const looks = cleanLooks(design.looks, id => names.has(id) || isPageItem(id));
  return withLooks({ ...design, fields, rows, breadcrumb: false }, looks);
}

function update(fields: PdpPlacement[], name: string, patch: Partial<PdpPlacement>): PdpPlacement[] {
  return fields.map(p => (p.name === name ? { ...p, ...patch } : p));
}
export const setStyle = (fields: PdpPlacement[], name: string, style: PdpStyle) => update(fields, name, { style });
export const setLabel = (fields: PdpPlacement[], name: string, label: string) => update(fields, name, { label: label.slice(0, 60) });

/**
 * Show an item: at the end of the last cell of the first row that isn't just
 * Back and the breadcrumb (adding a row if there is none).
 */
export function showItem(rows: PdpRow[], id: string): PdpRow[] {
  const grid = rows.length ? rows : addRow(rows);
  const nav = (r: PdpRow) => r.cells.every(c => c.boxes.every(b => b.items.every(i => i === BACK_ITEM || i === CRUMBS_ITEM)))
    && r.cells.some(c => c.boxes.some(b => b.items.length));
  const row = Math.max(0, grid.findIndex(r => !nav(r)));
  const c = grid[row].cells.length - 1;
  return placeItem(grid, id, { row, cell: c, box: grid[row].cells[c].boxes.length - 1 });
}

/** The design for products from one index: the page's own, or that source tab's on a pipeline page. */
export function designFor(config: PageConfig, indexId: string): PdpDesign {
  const saved = config.pipeline_id ? config.tabs?.[indexId]?.pdp : config.pdp;
  const d = { ...defaultDesign(), ...(saved ?? {}) };
  // Saved before the grid: show its fields in the default layout.
  if (!d.rows?.length && d.fields.length) d.rows = presetRows('image-left', everything(d.fields), d.fields);
  else d.rows = withNavRow(cleanRows(d.rows, new Set(d.fields.map(f => f.name))), saved?.breadcrumb ?? !!saved);
  const names = new Set(d.fields.map(f => f.name));
  return withLooks({ ...d, breadcrumb: false }, cleanLooks(d.looks, id => names.has(id) || isPageItem(id)));
}

/** The config with one index's design replaced. */
export function withDesign(config: PageConfig, indexId: string, design: PdpDesign): PageConfig {
  if (!config.pipeline_id) return { ...config, pdp: design };
  return { ...config, tabs: { ...config.tabs, [indexId]: { ...config.tabs?.[indexId], pdp: design } } };
}

/** The index whose products the designer edits: the page's index, or a pipeline source tab. */
export function designIndexId(config: PageConfig, tab: string, tabKeys: string[]): string {
  if (!config.pipeline_id) return config.index_id;
  const sources = tabKeys.filter(k => k !== 'all');
  return sources.includes(tab) ? tab : sources[0] ?? '';
}

/** A field's label: the design's override, else ISP's, else the field name. */
export function labelOf(p: PdpPlacement, labels: Record<string, string>): string {
  return p.label || labels[p.name] || p.name;
}
