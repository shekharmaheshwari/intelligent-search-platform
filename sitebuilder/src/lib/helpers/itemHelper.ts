// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
/** Field access for ISP documents, whose data may sit top-level or in a JSON `metadata` string. */

export function parseMeta(item: Record<string, any>): Record<string, any> {
  const m = item?.metadata;
  if (!m) return {};
  if (typeof m !== 'string') return m;
  try { return JSON.parse(m) ?? {}; } catch { return {}; }
}

/** A field's value from the document, falling back to its metadata. */
export function field(item: Record<string, any>, name: string, meta = parseMeta(item)): any {
  if (!name) return undefined;
  return item?.[name] ?? meta[name];
}

const IMAGE_FALLBACKS = ['images', 'image', 'image_url', 'thumbnail', 'photo', 'img'];

function toList(v: unknown): string[] {
  if (!v) return [];
  if (Array.isArray(v)) return v.map(x => String(x ?? '').trim()).filter(Boolean);
  if (typeof v === 'string') return v.split(',').map(s => s.trim()).filter(Boolean);
  return [];
}

/** Every image URL for an item: the configured field first, then common fallbacks, de-duplicated. */
export function allImages(item: Record<string, any>, imageField: string): string[] {
  const meta = parseMeta(item);
  const out: string[] = [];
  for (const f of [imageField, ...IMAGE_FALLBACKS]) {
    for (const url of toList(field(item, f, meta))) if (!out.includes(url)) out.push(url);
  }
  return out;
}

export function colorOptions(item: Record<string, any>): string[] {
  const meta = parseMeta(item);
  return toList(field(item, 'color_options', meta) ?? field(item, 'colors', meta));
}

export function inStock(item: Record<string, any>): boolean {
  return field(item, 'in_stock') !== false;
}

/** At or below this many units, an in-stock item shows "Low stock". */
export const LOW_STOCK_AT = 5;

/** in / low / out, from `in_stock` and an inventory count when the index has one. */
export function stockLevel(item: Record<string, any>): 'in' | 'low' | 'out' {
  if (!inStock(item)) return 'out';
  const n = Number(field(item, 'inventory_quantity') ?? field(item, 'stock_quantity'));
  if (Number.isFinite(n) && n <= 0) return 'out';
  return Number.isFinite(n) && n <= LOW_STOCK_AT ? 'low' : 'in';
}

export function formatPrice(v: unknown): string {
  const n = Number(v);
  if (v == null || v === '' || Number.isNaN(n)) return '';
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(n);
}

/** Best-effort CSS colour for a colour name like "Midnight Black" (falls back to grey). */
export function colorToCss(name: string): string {
  const words = name.toLowerCase().split(/[\s/-]+/).reverse();
  if (typeof CSS !== 'undefined' && CSS.supports) {
    for (const w of words) if (CSS.supports('color', w)) return w;
  }
  return '#d1d5db';
}
