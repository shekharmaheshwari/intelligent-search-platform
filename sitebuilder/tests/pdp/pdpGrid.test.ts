// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import {
  addRow, cellOf, cleanRows, evenWidths, moveRow, placeItem, placed, presetRows, removeRow, setBoxed, setBoxes, setCells, setWidth, shiftItem,
} from '../../src/lib/pdp/pdpGrid';
import { CART_ITEM, type PdpBox, type PdpCell, type PdpPlacement, type PdpRow } from '../../src/lib/pdp/pdpTypes';

const B = (items: string[] = [], boxed = false): PdpBox => ({ items, boxed });
const C = (width: number, ...boxes: PdpBox[]): PdpCell => ({ width, boxes: boxes.length ? boxes : [B()] });
const grid = (): PdpRow[] => [
  { cells: [C(50, B(['img'])), C(50, B(['title', 'price']), B(['cartless']))] },
  { cells: [C(100, B(['desc']))] },
];
const widths = (rows: PdpRow[]) => rows.map(r => r.cells.map(c => c.width));
const items = (rows: PdpRow[], r: number, c: number, b = 0) => rows[r].cells[c].boxes[b].items;

describe('product page grid', () => {
  it('splits 100 evenly', () => {
    expect(evenWidths(1)).toEqual([100]);
    expect(evenWidths(3)).toEqual([34, 33, 33]);
    expect(evenWidths(4)).toEqual([25, 25, 25, 25]);
  });

  it('moves anything to any box, before another item or at the end', () => {
    let g = placeItem(grid(), 'desc', { row: 0, cell: 1, box: 0 }, 'price');
    expect(items(g, 0, 1)).toEqual(['title', 'desc', 'price']);
    expect(items(g, 1, 0)).toEqual([]);
    g = placeItem(g, 'title', { row: 0, cell: 1, box: 1 });
    expect(items(g, 0, 1, 1)).toEqual(['cartless', 'title']);
    expect(cellOf(g, 'title')).toEqual({ row: 0, cell: 1, box: 1 });
    expect(placed(placeItem(g, 'title', null))).not.toContain('title');
    expect(placeItem(grid(), 'img', { row: 0, cell: 0, box: 5 })).toEqual(placeItem(grid(), 'img', null));
    expect(placeItem(grid(), 'title', { row: 0, cell: 1, box: 0 }, 'title')).toEqual(grid());
  });

  it('shifts an item within its box', () => {
    expect(items(shiftItem(grid(), 'price', -1), 0, 1)).toEqual(['price', 'title']);
    expect(items(shiftItem(grid(), 'title', 1), 0, 1)).toEqual(['price', 'title']);
    expect(shiftItem(grid(), 'title', -1)).toEqual(grid());
    expect(shiftItem(grid(), 'price', 1)).toEqual(grid());     // never jumps into the next box
  });

  it('adds, removes and reorders rows', () => {
    expect(widths(addRow(grid(), 3))).toEqual([[50, 50], [100], [34, 33, 33]]);
    expect(addRow([], 1)[0].cells[0].boxes).toEqual([B()]);
    expect(removeRow(grid(), 0)).toEqual([grid()[1]]);
    expect(moveRow(grid(), 1, -1)[0]).toEqual(grid()[1]);
    expect(moveRow(grid(), 0, -1)).toEqual(grid());
    expect(addRow(Array.from({ length: 12 }, () => grid()[1]))).toHaveLength(12);
  });

  it('changes the number of cells without losing items', () => {
    expect(widths(setCells(grid(), 1, 3))[1]).toEqual([34, 33, 33]);
    const one = setCells(grid(), 0, 1);
    expect(one[0].cells).toEqual([C(100, B(['img', 'title', 'price', 'cartless']))]);
    expect(widths(setCells(grid(), 0, 9))[0]).toEqual([25, 25, 25, 25]);
  });

  it('stacks boxes in a cell without losing items', () => {
    const three = setBoxes(grid(), 1, 0, 3);
    expect(three[1].cells[0].boxes).toEqual([B(['desc']), B(), B()]);
    expect(setBoxes(grid(), 0, 1, 1)[0].cells[1].boxes).toEqual([B(['title', 'price', 'cartless'])]);
    expect(setBoxes(grid(), 1, 0, 9)[1].cells[0].boxes).toHaveLength(4);
    expect(setBoxes(grid(), 1, 0, 0)).toEqual(grid());          // at least one box
    expect(setBoxed(grid(), 0, 1, 1, true)[0].cells[1].boxes.map(b => b.boxed)).toEqual([false, true]);
  });

  it('resizes a cell against its neighbour, never below the minimum', () => {
    expect(widths(setWidth(grid(), 0, 0, 65))[0]).toEqual([65, 35]);
    expect(widths(setWidth(grid(), 0, 1, 70))[0]).toEqual([30, 70]);
    expect(widths(setWidth(grid(), 0, 0, 99))[0]).toEqual([90, 10]);
    expect(widths(setWidth(grid(), 0, 0, -5))[0]).toEqual([10, 90]);
    expect(setWidth(grid(), 1, 0, 40)).toEqual(grid());          // a one-cell row stays full width
  });

  it('lays items out again from a ready-made grid', () => {
    const fields: PdpPlacement[] = [
      { name: 'img', style: 'gallery', label: '' }, { name: 'title', style: 'heading', label: '' },
      { name: 'price', style: 'price', label: '' }, { name: 'desc', style: 'richtext', label: '' },
    ];
    const all = ['img', 'title', 'price', 'desc', CART_ITEM];
    expect(presetRows('image-right', all, fields)[0].cells.map(c => c.boxes[0].items)).toEqual([['title', 'price', CART_ITEM], ['img']]);
    expect(presetRows('stacked', all, fields).map(r => r.cells[0].boxes[0].items)).toEqual([['img'], ['title', 'price', CART_ITEM], ['desc']]);
    const three = presetRows('three-column', all, fields)[0].cells;
    expect(three.map(c => c.width)).toEqual([40, 35, 25]);
    expect(three[2]).toEqual(C(25, B(['price', CART_ITEM], true)));
  });

  it('cleans saved rows: unknown or repeated items dropped, bad widths evened out', () => {
    const bad = [
      { cells: [C(70, B(['img', 'ghost', CART_ITEM]), B(['img'])), C(70)] },
      { cells: [] },
    ] as PdpRow[];
    expect(cleanRows(bad, new Set(['img']))).toEqual([{ cells: [C(50, B(['img', CART_ITEM]), B()), C(50)] }]);
  });

  it('reads cells saved before boxes as one box', () => {
    const old = [{ cells: [{ width: 100, items: ['img', 'ghost'], boxed: true }] }] as unknown as PdpRow[];
    expect(cleanRows(old, new Set(['img']))).toEqual([{ cells: [C(100, B(['img'], true))] }]);
  });
});

describe('page items and alignment', () => {
  it('keeps Back and the breadcrumb like the cart, and stores alignment only when not left', async () => {
    const { setAlign } = await import('../../src/lib/pdp/pdpGrid');
    const rows = [{ cells: [{ width: 100, boxes: [{ items: ['@back', '@crumbs', '@cart', '@other'], boxed: false, align: 'end' as const }] }] }];
    const clean = cleanRows(rows, new Set());
    expect(clean[0].cells[0].boxes[0]).toEqual({ items: ['@back', '@crumbs', '@cart'], boxed: false, align: 'end' });
    expect(setAlign(clean, 0, 0, 0, 'start')[0].cells[0].boxes[0]).toEqual({ items: ['@back', '@crumbs', '@cart'], boxed: false });
  });
});

describe('row and cell spacing', () => {
  it('sets padding and margin on a row or a cell, kept in range, and left out when 0', async () => {
    const { setLook: setSpacing } = await import('../../src/lib/pdp/pdpGrid');
    let g = setSpacing(grid(), 0, null, { pad: 16 });
    g = setSpacing(g, 0, 1, { margin: 500 });
    expect([g[0].pad, g[0].margin, g[0].cells[1].margin]).toEqual([16, undefined, 120]);
    expect(setSpacing(g, 0, null, { pad: 0 })[0]).not.toHaveProperty('pad');
    expect(setSpacing(g, 7, null, { pad: 8 })).toEqual(g);
  });

  it('keeps spacing through other edits and when cleaning saved rows', async () => {
    const { setLook: setSpacing } = await import('../../src/lib/pdp/pdpGrid');
    const g = setSpacing(setSpacing(grid(), 0, null, { pad: 12, margin: 8 }), 0, 0, { pad: 20 });
    const after = setWidth(setCells(placeItem(g, 'desc', { row: 0, cell: 0, box: 0 }), 0, 2), 0, 0, 60);
    expect([after[0].pad, after[0].margin, after[0].cells[0].pad]).toEqual([12, 8, 20]);
    expect(cleanRows(after, new Set(['img', 'desc']))[0]).toMatchObject({ pad: 12, margin: 8, cells: [{ pad: 20 }, {}] });
    expect(cleanRows([{ cells: [C(100)], pad: -4 }] as PdpRow[], new Set())[0]).not.toHaveProperty('pad');
  });
});
