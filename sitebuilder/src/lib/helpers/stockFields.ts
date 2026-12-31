// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * What a document says about its stock, from the usual field names — the same
 * rules ISP's cart and checkout use (backend services/domain/stock_fields.py):
 * in_stock / available (yes/no), then stock / inventory counts, then words like
 * availabilityStatus "In Stock" / "Out of Stock". Unknown → null.
 */
import { field, parseMeta } from './itemHelper.js';

const YES_NO = ['in_stock', 'available'];
const COUNTS = ['stock', 'inventory', 'inventory_quantity', 'stock_quantity'];
const WORDS = ['availabilityStatus', 'availability', 'availability_status', 'stock_status'];
const OUT = new Set(['out of stock', 'outofstock', 'out_of_stock', 'sold out', 'soldout', 'unavailable', 'discontinued']);
const IN = new Set(['in stock', 'instock', 'in_stock', 'available', 'low stock', 'limited stock', 'few left']);

export interface IndexedStock { available: boolean | null; quantity: number | null }

function yesNo(v: unknown): boolean | null {
  if (typeof v === 'boolean') return v;
  if (typeof v === 'string' && ['true', 'false'].includes(v.trim().toLowerCase())) return v.trim().toLowerCase() === 'true';
  return null;
}

function count(v: unknown): number | null {
  if (typeof v === 'boolean' || v == null || v === '') return null;
  const n = Math.trunc(Number(v));
  return Number.isFinite(n) ? Math.max(n, 0) : null;
}

export function readStock(item: Record<string, any>): IndexedStock {
  const meta = parseMeta(item);
  for (const f of YES_NO) {
    const b = yesNo(field(item, f, meta));
    if (b !== null) return { available: b, quantity: null };
  }
  for (const f of COUNTS) {
    const n = count(field(item, f, meta));
    if (n !== null) return { available: n > 0, quantity: n };
  }
  for (const f of WORDS) {
    const w = String(field(item, f, meta) ?? '').trim().toLowerCase();
    if (OUT.has(w)) return { available: false, quantity: null };
    if (IN.has(w)) return { available: true, quantity: null };
  }
  return { available: null, quantity: null };
}
