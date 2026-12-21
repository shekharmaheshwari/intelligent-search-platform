// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Reading section content safely: strings, lists of objects, links and images. */
import { safeImage } from '../../../lib/helpers/themeHelper.js';
import { safeHref } from '../../../lib/helpers/linkHelper.js';

export const str = (v: unknown, max = 2000): string => (typeof v === 'string' ? v.trim().slice(0, max) : '');

/** Objects from a content list, at most `max`. */
export function items(v: unknown, max = 24): Record<string, unknown>[] {
  return Array.isArray(v) ? v.filter(x => x && typeof x === 'object').slice(0, max) as Record<string, unknown>[] : [];
}

export const img  = (v: unknown) => safeImage(v);
export const href = (v: unknown) => safeHref(v);

export const RATIOS: Record<string, string> = { square: '1 / 1', landscape: '4 / 3', wide: '16 / 9', portrait: '4 / 5' };
export const ratio = (v: unknown, fallback = 'landscape') => RATIOS[str(v)] ?? RATIOS[fallback];
