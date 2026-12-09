// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

/**
 * Card mapping for the admin preview. Mirrors the backend's
 * ``services/domain/pipeline/mapping.py`` so the preview shows what shoppers see.
 */
import { CARD_ROLES, type CardRole } from './types';

const SEGMENT = /^([^[\]]+)((?:\[\d+\])*)$/;

/** Read ``price.amount`` or ``images[0].url``; undefined when any step is missing. */
export function resolvePath(doc: unknown, path: string): unknown {
  if (!path) return undefined;
  let cur: unknown = doc;
  for (const part of path.split('.')) {
    const m = SEGMENT.exec(part);
    if (!m || cur === null || typeof cur !== 'object' || Array.isArray(cur)) return undefined;
    cur = (cur as Record<string, unknown>)[m[1]];
    for (const [, idx] of m[2].matchAll(/\[(\d+)\]/g)) {
      const i = Number(idx);
      if (!Array.isArray(cur) || i >= cur.length) return undefined;
      cur = cur[i];
    }
  }
  return cur;
}

/** Every role's value; an unmapped role falls back to the field of the same name. */
export function cardFor(doc: unknown, mapping: Partial<Record<CardRole, string>>): Record<CardRole, unknown> {
  const out = {} as Record<CardRole, unknown>;
  for (const role of CARD_ROLES) out[role] = resolvePath(doc, mapping[role] || role);
  return out;
}

/** Dot paths of a document's leaves, for field suggestions (arrays as ``[0]``). */
export function fieldPaths(doc: unknown, maxDepth = 3): string[] {
  const out: string[] = [];
  const walk = (v: unknown, prefix: string, depth: number) => {
    if (Array.isArray(v)) {
      if (v.length && depth < maxDepth) walk(v[0], `${prefix}[0]`, depth + 1);
      else if (prefix) out.push(prefix);
    } else if (v && typeof v === 'object' && depth < maxDepth) {
      for (const [k, child] of Object.entries(v)) {
        if (k === 'vec' || k.startsWith('_')) continue;
        walk(child, prefix ? `${prefix}.${k}` : k, depth + 1);
      }
    } else if (prefix) {
      out.push(prefix);
    }
  };
  walk(doc, '', 0);
  return out.sort();
}

/** Short text for a card value (strings, numbers, or the first item of a list). */
export function cardText(v: unknown): string {
  if (v === null || v === undefined) return '';
  if (Array.isArray(v)) return cardText(v[0]);
  if (typeof v === 'object') return '';
  return String(v);
}
