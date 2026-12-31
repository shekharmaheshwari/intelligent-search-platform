// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { box, cell, cleanRows, placeItem, placed, removeItem } from '../../src/lib/layout/layoutGrid';
import { responsiveCss } from '../../src/lib/layout/layoutResponsive';

describe('shared layout grid', () => {
  it('keeps only allowed ids, each once, and fixes widths', () => {
    const rows = cleanRows([{ cells: [cell(70, box(['a', 'x', 'a'])), cell(70, box(['b']))] }], id => id !== 'x');
    expect(placed(rows)).toEqual(['a', 'b']);
    expect(rows[0].cells.map(c => c.width)).toEqual([50, 50]);
  });

  it('places and removes items', () => {
    const rows = [{ cells: [cell(100, box(['a']))] }];
    const moved = placeItem(rows, 'b', { row: 0, cell: 0, box: 0 }, 'a');
    expect(placed(moved)).toEqual(['b', 'a']);
    expect(placed(removeItem(moved, 'a'))).toEqual(['b']);
  });

  it('writes tablet and mobile looks as media queries', () => {
    const css = responsiveCss({ rows: [{ cells: [cell(100)], tablet: { pad: 8 } }], looks: { a: { mobile: { font_size: 12 } } } });
    expect(css).toContain('@media (max-width:1024px)');
    expect(css).toContain('padding:8px !important');
    expect(css).toContain('@media (max-width:640px)');
  });
});
