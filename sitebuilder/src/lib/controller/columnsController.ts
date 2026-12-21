// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Sections editor actions inside a `columns` container: add or remove a column,
 * add, remove or move a section within a column. Edits to a child section's
 * content, variant or visibility use layoutController (it finds children too).
 */
import { get } from 'svelte/store';
import { config } from '../stores/builderStore.js';
import { update } from './layoutController.js';
import { LAYOUT_RULES, type Section, type SectionType } from '../layout/schema.js';

const R = LAYOUT_RULES;

function allIds(list: Section[], out = new Set<string>()): Set<string> {
  for (const s of list) { out.add(s.id); for (const c of s.children ?? []) allIds(c, out); }
  return out;
}

function withColumns(id: string, fn: (cols: Section[][], all: Section[]) => Section[][]): boolean {
  return update(sections => sections.map(s =>
    s.id === id && s.children ? { ...s, children: fn(s.children.map(c => [...c]), sections) } : s));
}

/** Types that can go inside a column of this page. */
export function columnTypes(): SectionType[] {
  const kind = get(config).kind ?? 'search';
  return (Object.keys(R.types) as SectionType[])
    .filter(t => !R.not_in_columns.includes(t) && R.types[t].kinds.includes(kind));
}

export const addColumn = (id: string) =>
  withColumns(id, cols => (cols.length < R.limits.columns_max ? [...cols, []] : cols));

/** Remove the last column, or column `at` (its sections go with it). */
export const removeColumn = (id: string, at?: number) =>
  withColumns(id, cols => (cols.length > R.limits.columns_min ? cols.filter((_, i) => i !== (at ?? cols.length - 1)) : cols));

export function addChild(id: string, column: number, type: SectionType): string | null {
  let child = '';
  const ok = withColumns(id, (cols, all) => {
    if (!cols[column] || !columnTypes().includes(type)) return cols;
    const ids = allIds(all);
    let n = 1;
    do child = `${id}-${type}${n > 1 ? `-${n}` : ''}`; while (ids.has(child) && ++n);
    cols[column].push({ id: child, role: child, type, visible: true, content: {},
                        style: { variant: R.types[type].variants[0], settings: {} } });
    return cols;
  });
  return ok && child ? child : null;
}

export const removeChild = (id: string, childId: string) =>
  withColumns(id, cols => cols.map(c => c.filter(s => s.id !== childId)));

export const moveChild = (id: string, childId: string, by: -1 | 1) =>
  withColumns(id, cols => cols.map(c => {
    const i = c.findIndex(s => s.id === childId);
    const j = i + by;
    if (i < 0 || j < 0 || j >= c.length) return c;
    [c[i], c[j]] = [c[j], c[i]];
    return c;
  }));
