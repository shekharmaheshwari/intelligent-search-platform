// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
/** Field access for ISP documents, whose data may sit top-level or in a JSON `metadata` string. */
import { readStock } from './stockFields.js';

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

/** Shown as in stock unless the document says it isn't (unknown counts as in stock, like the cart). */
export function inStock(item: Record<string, any>): boolean {
  return readStock(item).available !== false;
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
