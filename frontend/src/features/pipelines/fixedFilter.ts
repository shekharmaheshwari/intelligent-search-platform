// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

/**
 * Fixed filters are edited as text in Typesense's own syntax:
 *
 *     in_stock:=true && brand:=[Aurora, `Acme, Inc`]
 *
 * Clauses are joined with ``&&``; a field takes one value or a ``[list]``.
 * A value that contains ``,``, ``[``, ``]``, ``&&`` or edge spaces is wrapped
 * in backticks, so ``formatFixedFilter`` → ``parseFixedFilter`` gives back
 * exactly the stored values. Backticks themselves cannot appear in a value.
 */
import type { FieldFilter } from './types';

const CLAUSE = /^([A-Za-z0-9_.]+)\s*:=\s*([\s\S]+)$/;

/** Split on ``sep`` outside backticks; null when a backtick is left open. */
function splitOutsideQuotes(text: string, sep: string): string[] | null {
  const parts: string[] = [];
  let quoted = false;
  let start = 0;
  for (let i = 0; i < text.length; i++) {
    if (text[i] === '`') quoted = !quoted;
    else if (!quoted && text.startsWith(sep, i)) {
      parts.push(text.slice(start, i));
      start = i + sep.length;
      i += sep.length - 1;
    }
  }
  if (quoted) return null;
  parts.push(text.slice(start));
  return parts;
}

/** One value: `quoted` keeps everything inside; bare values are trimmed. */
function readValue(raw: string): { value: string | null; error: string | null } {
  const v = raw.trim();
  if (v.length >= 2 && v.startsWith('`') && v.endsWith('`') && !v.slice(1, -1).includes('`')) {
    return { value: v.slice(1, -1), error: null };
  }
  if (v.includes('`')) return { value: null, error: `Wrap the whole value in backticks: ${v}` };
  return { value: v || null, error: null };
}

export function parseFixedFilter(text: string): { value: FieldFilter; error: string | null } {
  const fail = (error: string) => ({ value: {}, error });
  const value: FieldFilter = {};
  const trimmed = text.trim();
  if (!trimmed) return { value, error: null };
  const clauses = splitOutsideQuotes(trimmed, '&&');
  if (!clauses) return fail('A backtick ` is not closed');
  for (const raw of clauses) {
    const clause = raw.trim();
    const m = CLAUSE.exec(clause);
    if (!m) return fail(`Expected field:=value, got “${clause || '(empty)'}”`);
    const [, field, rhs] = m;
    const list = rhs.trim();
    let items: string[] | null = [list];
    if (list.startsWith('[')) {
      if (!list.endsWith(']')) return fail(`Missing ] in “${clause}”`);
      items = splitOutsideQuotes(list.slice(1, -1), ',');
    }
    if (!items) return fail('A backtick ` is not closed');
    const values: string[] = [];
    for (const item of items) {
      const r = readValue(item);
      if (r.error) return fail(r.error);
      if (r.value !== null) values.push(r.value);
    }
    if (!values.length) return fail(`No value for ${field}`);
    if (field in value) return fail(`${field} appears twice`);
    value[field] = values;
  }
  return { value, error: null };
}

const NEEDS_QUOTES = /[,[\]]|&&|^\s|\s$/;

function formatValue(v: string): string {
  return NEEDS_QUOTES.test(v) || v === '' ? `\`${v}\`` : v;
}

export function formatFixedFilter(filter: FieldFilter): string {
  return Object.entries(filter)
    .filter(([, vs]) => vs.length)
    .map(([f, vs]) => `${f}:=${vs.length === 1 ? formatValue(vs[0]) : `[${vs.map(formatValue).join(', ')}]`}`)
    .join(' && ');
}
