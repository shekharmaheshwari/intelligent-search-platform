// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import {
  enabledCount, filterRows, isDirty, productPath, relabel, setAll, toBody, toggleField,
} from '../../../src/features/pdp/pdp.helpers';
import type { PdpFieldRow } from '../../../src/features/pdp/types';

const rows: PdpFieldRow[] = [
  { name: 'title', label: 'Name', enabled: true, type: 'text', sample: 'Planter', missing: false },
  { name: 'supplier_cost', label: 'Cost', enabled: false, type: 'number', sample: '11.2', missing: false },
];

describe('pdp helpers', () => {
  it('toggles and relabels one field without touching the others', () => {
    const t = toggleField(rows, 'supplier_cost', true);
    expect(t.map(r => r.enabled)).toEqual([true, true]);
    expect(rows[1].enabled).toBe(false);                       // input not mutated
    expect(relabel(rows, 'title', 'Product').map(r => r.label)).toEqual(['Product', 'Cost']);
  });

  it('turns every field on or off and counts them', () => {
    expect(enabledCount(setAll(rows, true))).toBe(2);
    expect(enabledCount(setAll(rows, false))).toBe(0);
    expect(enabledCount(rows)).toBe(1);
  });

  it('filters by name or label, ignoring case and spaces', () => {
    expect(filterRows(rows, ' COST ').map(r => r.name)).toEqual(['supplier_cost']);
    expect(filterRows(rows, 'name').map(r => r.name)).toEqual(['title']);
    expect(filterRows(rows, '')).toBe(rows);
  });

  it('saves every row in order with trimmed labels and no display-only keys', () => {
    expect(toBody(true, relabel(rows, 'title', '  Name  '))).toEqual({
      enabled: true,
      fields: [
        { name: 'title', label: 'Name', enabled: true },
        { name: 'supplier_cost', label: 'Cost', enabled: false },
      ],
    });
  });

  it('is dirty only when something that is saved changed', () => {
    expect(isDirty(false, rows, false, rows)).toBe(false);
    expect(isDirty(true, rows, false, rows)).toBe(true);
    expect(isDirty(false, toggleField(rows, 'title', false), false, rows)).toBe(true);
    expect(isDirty(false, [{ ...rows[0], sample: 'other' }, rows[1]], false, rows)).toBe(false);
  });

  it('builds the public product path, encoding ids', () => {
    expect(productPath('garden', 'a/b')).toBe('/indexes/garden/products/a%2Fb');
    expect(productPath('garden', '')).toBe('/indexes/garden/products/%7Bid%7D');
  });
});
