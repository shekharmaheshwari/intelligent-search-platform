// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Rail filters as editable text: one "field: value, value" per line. */
export function filtersFromText(text: string): Record<string, string[]> | undefined {
  const out: Record<string, string[]> = {};
  for (const line of text.split('\n')) {
    const at = line.indexOf(':');
    if (at < 1) continue;
    const field = line.slice(0, at).trim();
    const values = line.slice(at + 1).split(',').map(v => v.trim()).filter(Boolean);
    if (/^[A-Za-z0-9_.-]{1,64}$/.test(field) && values.length) out[field] = [...(out[field] ?? []), ...values].slice(0, 20);
  }
  return Object.keys(out).length ? out : undefined;
}

export function filtersToText(value: unknown): string {
  if (!value || typeof value !== 'object') return '';
  return Object.entries(value as Record<string, unknown>)
    .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(', ') : ''}`).join('\n');
}
