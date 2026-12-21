// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Builder-side check of a composed layout (site-shared + page sections), so the
 * builder can refuse a change before saving. The backend runs the same rules
 * (isp/services/infra/site_layout/validate.py) and is authoritative.
 */
import { RAIL_TYPE, railProblems } from './rails.js';
import { LAYOUT_RULES as R, type PageKind, type Region, type Section } from './schema.js';

const ID_RE  = new RegExp(`^[A-Za-z0-9_-]{1,${R.limits.id}}$`);
const URL_RE = /^(|https?:\/\/\S+|\/\S*|#\S*|mailto:\S+|tel:[+\d\s()-]+|data:image\/(png|jpeg|webp|gif|svg\+xml);base64,[A-Za-z0-9+/=]+)$/;

function* walk(sections: Section[], depth = 0): Generator<[Section, number]> {
  for (const s of sections) {
    yield [s, depth];
    for (const col of s.children ?? []) yield* walk(col, depth + 1);
  }
}

function checkValue(value: unknown, path: string, out: string[], depth = 0): void {
  const lim = R.limits;
  if (depth > lim.depth) { out.push(`${path}: nested too deeply`); return; }
  if (typeof value === 'string') {
    const key = path.split('.').pop()!.replace(/\[\d+\]$/, '');
    if (R.url_keys.includes(key)) {
      if (!URL_RE.test(value.trim())) out.push(`${path}: not an allowed link or image URL`);
    } else {
      const cap = key === 'markdown' ? lim.markdown : lim.string;
      if (value.length > cap) out.push(`${path}: longer than ${cap} characters`);
    }
  } else if (Array.isArray(value)) {
    if (value.length > lim.list) out.push(`${path}: more than ${lim.list} items`);
    value.forEach((v, i) => checkValue(v, `${path}[${i}]`, out, depth + 1));
  } else if (value && typeof value === 'object') {
    for (const [k, v] of Object.entries(value)) checkValue(v, `${path}.${k}`, out, depth + 1);
  }
}

function checkSection(s: Section, kind: PageKind, inColumns: boolean, out: string[]): void {
  const where = `section '${s.id}'`;
  const spec = R.types[s.type];
  if (!spec) { out.push(`${where}: unknown type '${s.type}'`); return; }
  if (!ID_RE.test(s.id ?? '')) out.push(`${where}: invalid id`);
  if (!ID_RE.test(s.role ?? '')) out.push(`${where}: invalid role`);
  if (!spec.kinds.includes(kind)) out.push(`${where}: a ${kind} page can't have a '${s.type}' section`);
  if (inColumns) {
    if (R.not_in_columns.includes(s.type)) out.push(`${where}: '${s.type}' can't be placed inside columns`);
  } else if (!s.region || !spec.regions.includes(s.region)) {
    out.push(`${where}: '${s.type}' can't be in region '${s.region}' (allowed: ${spec.regions.join(', ')})`);
  }
  if (!spec.variants.includes(s.style?.variant)) out.push(`${where}: unknown variant '${s.style?.variant}' for '${s.type}'`);
  else {
    const placed = spec.variant_regions?.[s.style.variant];
    if (placed && !inColumns && !placed.includes(s.region as Region)) {
      out.push(`${where}: the '${s.style.variant}' ${s.type} goes in ${placed.join(' or ')}`);
    }
  }
  for (const [part, allowed, data] of [
    ['content', spec.content, s.content], ['settings', spec.style, s.style?.settings],
  ] as const) {
    for (const [key, value] of Object.entries(data ?? {})) {
      if (!allowed.includes(key)) out.push(`${where}: '${key}' is not a ${part} field of '${s.type}'`);
      else checkValue(value, `${where}.${part}.${key}`, out);
    }
  }
  if (s.type === RAIL_TYPE && s.content) out.push(...railProblems(s.content, where));
  if (s.children) {
    if (!spec.container) out.push(`${where}: only 'columns' can have children`);
    else if (s.children.length < R.limits.columns_min || s.children.length > R.limits.columns_max) {
      out.push(`${where}: columns need ${R.limits.columns_min}–${R.limits.columns_max} columns`);
    }
  } else if (spec.container) out.push(`${where}: columns need children`);
}

/** Every problem with the composed page; empty when valid. */
export function layoutProblems(sections: Section[], kind: PageKind = 'search', shared: Section[] = []): string[] {
  const out: string[] = [];
  const flat = [...walk([...shared, ...sections])];
  if (flat.length > R.limits.sections) out.push(`more than ${R.limits.sections} sections`);

  const ids = new Set<string>(), roles = new Set<string>();
  const counts: Record<string, number> = {};
  for (const [s, depth] of flat) {
    if (depth > 1) out.push(`section '${s.id}': columns can't be nested`);
    checkSection(s, kind, depth > 0, out);
    if (ids.has(s.id)) out.push(`duplicate section id '${s.id}'`);
    if (roles.has(s.role)) out.push(`duplicate section role '${s.role}'`);
    ids.add(s.id); roles.add(s.role);
    counts[s.type] = (counts[s.type] ?? 0) + 1;
  }
  for (const [type, spec] of Object.entries(R.types)) {
    const n = counts[type] ?? 0;
    if (spec.max != null && n > spec.max) out.push(`at most ${spec.max} '${type}' section${spec.max > 1 ? 's' : ''} per page (found ${n})`);
    if (kind === 'search' && spec.min_search && n < spec.min_search) out.push(`a search page needs a '${type}' section`);
    if (n && spec.requires && !counts[spec.requires]) out.push(`'${type}' needs a '${spec.requires}' section on the page`);
  }
  return out;
}

/** Whether another section of `type` may be added to `region` (builder palette). */
export function canAdd(sections: Section[], type: Section['type'], region: Section['region'], kind: PageKind = 'search', shared: Section[] = []): boolean {
  const spec = R.types[type];
  if (!spec || !region || !spec.regions.includes(region) || !spec.kinds.includes(kind)) return false;
  const n = [...walk([...shared, ...sections])].filter(([s]) => s.type === type).length;
  return spec.max == null || n < spec.max;
}
