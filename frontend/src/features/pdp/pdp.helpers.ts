// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import type { PdpConfigBody, PdpFieldRow } from './types';

/** Rows with one field switched on or off. */
export function toggleField(rows: PdpFieldRow[], name: string, enabled: boolean): PdpFieldRow[] {
  return rows.map(r => (r.name === name ? { ...r, enabled } : r));
}

/** Rows with one field's display label changed. */
export function relabel(rows: PdpFieldRow[], name: string, label: string): PdpFieldRow[] {
  return rows.map(r => (r.name === name ? { ...r, label } : r));
}

/** Every row on, or every row off. */
export function setAll(rows: PdpFieldRow[], enabled: boolean): PdpFieldRow[] {
  return rows.map(r => ({ ...r, enabled }));
}

/** Rows whose name or label contains the filter text (case-insensitive). */
export function filterRows(rows: PdpFieldRow[], text: string): PdpFieldRow[] {
  const q = text.trim().toLowerCase();
  if (!q) return rows;
  return rows.filter(r => r.name.toLowerCase().includes(q) || r.label.toLowerCase().includes(q));
}

export function enabledCount(rows: PdpFieldRow[]): number {
  return rows.filter(r => r.enabled).length;
}

/** What to save: every row (so order and labels are kept), without the display-only keys. */
export function toBody(enabled: boolean, rows: PdpFieldRow[]): PdpConfigBody {
  return {
    enabled,
    fields: rows.map(r => ({ name: r.name, label: r.label.trim(), enabled: r.enabled })),
  };
}

/** True when the form differs from what was last loaded or saved. */
export function isDirty(enabled: boolean, rows: PdpFieldRow[], savedEnabled: boolean, savedRows: PdpFieldRow[]): boolean {
  return JSON.stringify(toBody(enabled, rows)) !== JSON.stringify(toBody(savedEnabled, savedRows));
}

/** The public product URL for a document, for the API hint and preview. */
export function productPath(indexId: string, docId: string): string {
  return `/indexes/${encodeURIComponent(indexId)}/products/${encodeURIComponent(docId || '{id}')}`;
}
