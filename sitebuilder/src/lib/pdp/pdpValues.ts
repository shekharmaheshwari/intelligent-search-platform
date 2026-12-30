// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Turning product field values into something to show. Pure functions. */
import { safeImage } from '../helpers/themeHelper.js';

/** A list from an array or a comma-separated string. */
export function asList(v: unknown): string[] {
  if (Array.isArray(v)) return v.map(x => (typeof x === 'object' && x !== null ? JSON.stringify(x) : String(x ?? ''))).map(s => s.trim()).filter(Boolean);
  if (typeof v === 'string') return v.split(',').map(s => s.trim()).filter(Boolean);
  if (v == null || v === '') return [];
  return [String(v)];
}

/** Readable text for any value. */
export function asText(v: unknown): string {
  if (v == null) return '';
  if (typeof v === 'boolean') return v ? 'Yes' : 'No';
  if (Array.isArray(v)) return asList(v).join(', ');
  if (typeof v === 'object') return JSON.stringify(v);
  return String(v);
}

export function isTrue(v: unknown): boolean {
  if (typeof v === 'string') return !['false', '0', 'no', ''].includes(v.trim().toLowerCase());
  return Boolean(v);
}

/** Image URLs from a value: only http(s) and uploaded images. */
export function images(v: unknown): string[] {
  return asList(v).map(safeImage).filter(Boolean);
}

/** An http(s) link, else ''. Never javascript: or data: links. */
export function safeLink(v: unknown): string {
  const s = typeof v === 'string' ? v.trim() : '';
  return /^https?:\/\/\S+$/i.test(s) ? s : '';
}

/** True when the value has something to show. */
export function hasValue(v: unknown): boolean {
  if (v == null || v === '') return false;
  if (Array.isArray(v)) return v.length > 0;
  return true;
}
