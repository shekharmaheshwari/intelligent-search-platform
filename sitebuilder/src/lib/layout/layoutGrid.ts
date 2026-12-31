// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Grid rules shared by the product and cart page designers: pure functions over
 * rows of cells, each cell a stack of boxes. Every function returns new rows
 * and keeps each row's widths adding up to 100.
 */
import { GRID, type CellRef, type LayoutBox, type LayoutCell, type LayoutLook, type LayoutRow } from './layoutTypes.js';
import { lookOf, withLook, type LookDevice } from './layoutLook.js';

/** Left is the default and isn't stored. */
export const box = (items: string[] = [], boxed = false, align: LayoutBox['align'] = 'start'): LayoutBox =>
  (align && align !== 'start' ? { items, boxed, align } : { items, boxed });
export const cell = (width: number, ...boxes: LayoutBox[]): LayoutCell => ({ width, boxes: boxes.length ? boxes : [box()] });

/** n widths that add up to 100, e.g. 3 → 34, 33, 33. */
export function evenWidths(n: number): number[] {
  const base = Math.floor(100 / n);
  return Array.from({ length: n }, (_, i) => base + (i < 100 - base * n ? 1 : 0));
}

const cellItems = (c: LayoutCell) => c.boxes.flatMap(b => b.items);

/** Every placed item id, in reading order. */
export function placed(rows: LayoutRow[]): string[] {
  return rows.flatMap(r => r.cells.flatMap(cellItems));
}

/** Where an item is, or null when it is not shown. */
export function cellOf(rows: LayoutRow[], id: string): CellRef | null {
  for (let row = 0; row < rows.length; row++) {
    for (let c = 0; c < rows[row].cells.length; c++) {
      const b = rows[row].cells[c].boxes.findIndex(x => x.items.includes(id));
      if (b >= 0) return { row, cell: c, box: b };
    }
  }
  return null;
}

const boxAt = (rows: LayoutRow[], to: CellRef | null) => (to ? rows[to.row]?.cells[to.cell]?.boxes[to.box ?? 0] : undefined);

/** Change one cell; the rest stay as they are. */
function withCell(rows: LayoutRow[], row: number, index: number, change: (c: LayoutCell) => LayoutCell): LayoutRow[] {
  return rows.map((r, i) => (i !== row ? r : { ...r, cells: r.cells.map((c, j) => (j === index ? change(c) : c)) }));
}

/** Remove an item from wherever it is. */
export function removeItem(rows: LayoutRow[], id: string): LayoutRow[] {
  return rows.map(r => ({
    ...r,
    cells: r.cells.map(c => (cellItems(c).includes(id)
      ? { ...c, boxes: c.boxes.map(b => (b.items.includes(id) ? { ...b, items: b.items.filter(i => i !== id) } : b)) }
      : c)),
  }));
}

/** Put an item in a box before another item (null = at the end); to = null hides it. */
export function placeItem(rows: LayoutRow[], id: string, to: CellRef | null, before: string | null = null): LayoutRow[] {
  if (id === before) return rows;
  const out = removeItem(rows, id);
  const target = boxAt(out, to);
  if (!target) return out;
  const at = before ? target.items.indexOf(before) : -1;
  const items = at < 0 ? [...target.items, id] : [...target.items.slice(0, at), id, ...target.items.slice(at)];
  const bi = to!.box ?? 0;
  return withCell(out, to!.row, to!.cell, c => ({ ...c, boxes: c.boxes.map((b, i) => (i === bi ? { ...b, items } : b)) }));
}

/** Move an item one place up or down within its box. */
export function shiftItem(rows: LayoutRow[], id: string, dir: -1 | 1): LayoutRow[] {
  const at = cellOf(rows, id);
  if (!at) return rows;
  const items = boxAt(rows, at)!.items;
  const i = items.indexOf(id), j = i + dir;
  if (j < 0 || j >= items.length) return rows;
  return placeItem(rows, id, at, dir < 0 ? items[j] : items[j + 1] ?? null);
}

export function addRow(rows: LayoutRow[], cells = 1): LayoutRow[] {
  if (rows.length >= GRID.maxRows) return rows;
  return [...rows, { cells: evenWidths(cells).map(w => cell(w)) }];
}

/** Delete a row; its items are no longer shown. */
export function removeRow(rows: LayoutRow[], row: number): LayoutRow[] {
  return rows.filter((_, i) => i !== row);
}

export function moveRow(rows: LayoutRow[], row: number, dir: -1 | 1): LayoutRow[] {
  const j = row + dir;
  if (row < 0 || j < 0 || row >= rows.length || j >= rows.length) return rows;
  const out = rows.slice();
  [out[row], out[j]] = [out[j], out[row]];
  return out;
}

/** Put spilled items at the end of a cell's last box. */
const spillInto = (c: LayoutCell, spill: string[]): LayoutCell =>
  (spill.length ? { ...c, boxes: c.boxes.map((b, i) => (i === c.boxes.length - 1 ? { ...b, items: [...b.items, ...spill] } : b)) } : c);

/** Split a row into n even cells; items of removed cells move to the last cell kept. */
export function setCells(rows: LayoutRow[], row: number, n: number): LayoutRow[] {
  const r = rows[row];
  const count = Math.max(1, Math.min(GRID.maxCells, Math.round(n)));
  if (!r || count === r.cells.length) return rows;
  const kept = r.cells.slice(0, count);
  const spill = r.cells.slice(count).flatMap(cellItems);
  const cells = evenWidths(count).map((w, i) => {
    const c = { ...(kept[i] ?? cell(w)), width: w };
    return i === count - 1 ? spillInto(c, spill) : c;
  });
  return rows.map((x, i) => (i === row ? { ...x, cells } : x));
}

/** Stack n boxes in a cell; items of removed boxes move to the last box kept. */
export function setBoxes(rows: LayoutRow[], row: number, index: number, n: number): LayoutRow[] {
  const c = rows[row]?.cells[index];
  const count = Math.max(1, Math.min(GRID.maxBoxes, Math.round(n)));
  if (!c || count === c.boxes.length) return rows;
  const spill = c.boxes.slice(count).flatMap(b => b.items);
  const boxes = Array.from({ length: count }, (_, i) => c.boxes[i] ?? box());
  return withCell(rows, row, index, x => spillInto({ ...x, boxes }, spill));
}

/**
 * Resize a cell; its right-hand neighbour (or, for the last cell, its left one)
 * takes up the difference. Both stay at least GRID.minWidth wide.
 */
export function setWidth(rows: LayoutRow[], row: number, index: number, width: number): LayoutRow[] {
  const r = rows[row];
  if (!r || r.cells.length < 2 || !r.cells[index]) return rows;
  const other = index < r.cells.length - 1 ? index + 1 : index - 1;
  const pair = r.cells[index].width + r.cells[other].width;
  const w = Math.round(Math.min(pair - GRID.minWidth, Math.max(GRID.minWidth, Number.isFinite(width) ? width : 0)));
  const cells = r.cells.map((c, i) => (i === index ? { ...c, width: w } : i === other ? { ...c, width: pair - w } : c));
  return rows.map((x, i) => (i === row ? { ...x, cells } : x));
}

/** Set a row's look (cell = null) or one cell's. */
export function setLook(rows: LayoutRow[], row: number, cell: number | null, patch: Partial<LayoutLook>,
                        device: LookDevice = 'desktop'): LayoutRow[] {
  if (!rows[row]) return rows;
  if (cell === null) return rows.map((r, i) => (i === row ? withLook(r, patch, device) : r));
  return withCell(rows, row, cell, c => withLook(c, patch, device));
}

export function setAlign(rows: LayoutRow[], row: number, index: number, b: number, align: LayoutBox['align']): LayoutRow[] {
  return withCell(rows, row, index, c => ({ ...c, boxes: c.boxes.map((x, i) => (i === b ? box(x.items, x.boxed, align) : x)) }));
}

export function setBoxed(rows: LayoutRow[], row: number, index: number, b: number, boxed: boolean): LayoutRow[] {
  return withCell(rows, row, index, c => ({ ...c, boxes: c.boxes.map((x, i) => (i === b ? { ...x, boxed } : x)) }));
}

const ALIGNS = ['start', 'center', 'end'];

/** A saved cell's boxes; a cell saved before boxes (items, boxed) becomes one box. */
function savedBoxes(c: Partial<LayoutCell> & { items?: string[]; boxed?: boolean }): LayoutBox[] {
  const raw = Array.isArray(c.boxes) && c.boxes.length ? c.boxes : [{ items: c.items ?? [], boxed: !!c.boxed }];
  return raw.slice(0, GRID.maxBoxes);
}

/** Rows with only allowed ids (each once), at most GRID's limits, widths fixed. */
export function cleanRows(rows: LayoutRow[] | undefined, allowed: (id: string) => boolean): LayoutRow[] {
  const seen = new Set<string>();
  const keep = (id: string) => allowed(id) && !seen.has(id) && !!seen.add(id);
  return (rows ?? []).slice(0, GRID.maxRows).filter(r => r?.cells?.length).map(r => {
    const cells = r.cells.slice(0, GRID.maxCells);
    const total = cells.reduce((s, c) => s + (Number(c.width) || 0), 0);
    const widths = total === 100 && cells.every(c => c.width >= GRID.minWidth) ? cells.map(c => c.width) : evenWidths(cells.length);
    return withLook({
      cells: cells.map((c, i) => withLook({
        width: widths[i],
        boxes: savedBoxes(c).map(b => box((b?.items ?? []).filter(keep), !!b?.boxed, ALIGNS.includes(b?.align as string) ? b.align : 'start')),
      }, lookOf(c))),
    }, lookOf(r));
  });
}
