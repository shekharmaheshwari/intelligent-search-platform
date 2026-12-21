// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Content checks for product rails; mirrors backend site_layout/rails.py. */
export const RAIL_TYPE = 'product-rail';
export const RAIL_COUNT_MAX = 24;

export function railProblems(content: Record<string, unknown>, where: string): string[] {
  const out: string[] = [];
  const src = content.source as Record<string, unknown> | undefined;
  if (src !== undefined) {
    const keys = src && typeof src === 'object' ? Object.keys(src) : null;
    const set = ['index_id', 'pipeline_id'].filter(k => typeof src?.[k] === 'string' && src[k]);
    if (!keys || keys.some(k => k !== 'index_id' && k !== 'pipeline_id') || set.length !== 1) {
      out.push(`${where}: source needs exactly one of index_id or pipeline_id`);
    }
  }
  const count = content.count;
  if (count !== undefined && !(Number.isInteger(count) && (count as number) >= 1 && (count as number) <= RAIL_COUNT_MAX)) {
    out.push(`${where}: count must be 1–${RAIL_COUNT_MAX}`);
  }
  const f = content.filters;
  if (f !== undefined && !(f && typeof f === 'object' && !Array.isArray(f) &&
      Object.values(f).every(v => Array.isArray(v) && v.every(x => typeof x === 'string')))) {
    out.push(`${where}: filters must map a field to a list of values`);
  }
  return out;
}
