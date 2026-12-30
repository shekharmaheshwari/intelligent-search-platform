// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Product page grid rules: pure functions over rows of cells, each cell a stack
 * of boxes. Every function returns new rows and keeps each row's widths adding
 * up to 100.
 */
import { BACK_ITEM, CART_ITEM, CRUMBS_ITEM, GRID, isPageItem, type CellRef, type PdpBox, type PdpCell, type PdpPlacement, type PdpPreset, type PdpLook, type PdpRow, type PdpStyle } from './pdpTypes.js';
import { lookOf, withLook, type LookDevice } from './pdpLook.js';

/** Left is the default and isn't stored. */
const box = (items: string[] = [], boxed = false, align: PdpBox['align'] = 'start'): PdpBox =>
  (align && align !== 'start' ? { items, boxed, align } : { items, boxed });
const cell = (width: number, ...boxes: PdpBox[]): PdpCell => ({ width, boxes: boxes.length ? boxes : [box()] });

/** n widths that add up to 100, e.g. 3 → 34, 33, 33. */
export function evenWidths(n: number): number[] {
  const base = Math.floor(100 / n);
  return Array.from({ length: n }, (_, i) => base + (i < 100 - base * n ? 1 : 0));
}

const cellItems = (c: PdpCell) => c.boxes.flatMap(b => b.items);

/** Every placed item id, in reading order. */
export function placed(rows: PdpRow[]): string[] {
  return rows.flatMap(r => r.cells.flatMap(cellItems));
}

/** Where an item is, or null when it is not shown. */
export function cellOf(rows: PdpRow[], id: string): CellRef | null {
  for (let row = 0; row < rows.length; row++) {
    for (let c = 0; c < rows[row].cells.length; c++) {
      const b = rows[row].cells[c].boxes.findIndex(x => x.items.includes(id));
      if (b >= 0) return { row, cell: c, box: b };
    }
  }
  return null;
}

const boxAt = (rows: PdpRow[], to: CellRef | null) => (to ? rows[to.row]?.cells[to.cell]?.boxes[to.box ?? 0] : undefined);

/** Change one cell; the rest stay as they are. */
function withCell(rows: PdpRow[], row: number, index: number, change: (c: PdpCell) => PdpCell): PdpRow[] {
  return rows.map((r, i) => (i !== row ? r : { ...r, cells: r.cells.map((c, j) => (j === index ? change(c) : c)) }));
}

/** Remove an item from wherever it is. */
export function removeItem(rows: PdpRow[], id: string): PdpRow[] {
  return rows.map(r => ({
    ...r,
    cells: r.cells.map(c => (cellItems(c).includes(id)
      ? { ...c, boxes: c.boxes.map(b => (b.items.includes(id) ? { ...b, items: b.items.filter(i => i !== id) } : b)) }
      : c)),
  }));
}

/** Put an item in a box before another item (null = at the end); to = null hides it. */
export function placeItem(rows: PdpRow[], id: string, to: CellRef | null, before: string | null = null): PdpRow[] {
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
export function shiftItem(rows: PdpRow[], id: string, dir: -1 | 1): PdpRow[] {
  const at = cellOf(rows, id);
  if (!at) return rows;
  const items = boxAt(rows, at)!.items;
  const i = items.indexOf(id), j = i + dir;
  if (j < 0 || j >= items.length) return rows;
  return placeItem(rows, id, at, dir < 0 ? items[j] : items[j + 1] ?? null);
}

export function addRow(rows: PdpRow[], cells = 1): PdpRow[] {
  if (rows.length >= GRID.maxRows) return rows;
  return [...rows, { cells: evenWidths(cells).map(w => cell(w)) }];
}

/** Delete a row; its items are no longer shown. */
export function removeRow(rows: PdpRow[], row: number): PdpRow[] {
  return rows.filter((_, i) => i !== row);
}

export function moveRow(rows: PdpRow[], row: number, dir: -1 | 1): PdpRow[] {
  const j = row + dir;
  if (row < 0 || j < 0 || row >= rows.length || j >= rows.length) return rows;
  const out = rows.slice();
  [out[row], out[j]] = [out[j], out[row]];
  return out;
}

/** Put spilled items at the end of a cell's last box. */
const spillInto = (c: PdpCell, spill: string[]): PdpCell =>
  (spill.length ? { ...c, boxes: c.boxes.map((b, i) => (i === c.boxes.length - 1 ? { ...b, items: [...b.items, ...spill] } : b)) } : c);

/** Split a row into n even cells; items of removed cells move to the last cell kept. */
export function setCells(rows: PdpRow[], row: number, n: number): PdpRow[] {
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
export function setBoxes(rows: PdpRow[], row: number, index: number, n: number): PdpRow[] {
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
export function setWidth(rows: PdpRow[], row: number, index: number, width: number): PdpRow[] {
  const r = rows[row];
  if (!r || r.cells.length < 2 || !r.cells[index]) return rows;
  const other = index < r.cells.length - 1 ? index + 1 : index - 1;
  const pair = r.cells[index].width + r.cells[other].width;
  const w = Math.round(Math.min(pair - GRID.minWidth, Math.max(GRID.minWidth, Number.isFinite(width) ? width : 0)));
  const cells = r.cells.map((c, i) => (i === index ? { ...c, width: w } : i === other ? { ...c, width: pair - w } : c));
  return rows.map((x, i) => (i === row ? { ...x, cells } : x));
}

/** Set a row's look (cell = null) or one cell's. */
export function setLook(rows: PdpRow[], row: number, cell: number | null, patch: Partial<PdpLook>,
                        device: LookDevice = 'desktop'): PdpRow[] {
  if (!rows[row]) return rows;
  if (cell === null) return rows.map((r, i) => (i === row ? withLook(r, patch, device) : r));
  return withCell(rows, row, cell, c => withLook(c, patch, device));
}

export function setAlign(rows: PdpRow[], row: number, index: number, b: number, align: PdpBox['align']): PdpRow[] {
  return withCell(rows, row, index, c => ({ ...c, boxes: c.boxes.map((x, i) => (i === b ? box(x.items, x.boxed, align) : x)) }));
}

export function setBoxed(rows: PdpRow[], row: number, index: number, b: number, boxed: boolean): PdpRow[] {
  return withCell(rows, row, index, c => ({ ...c, boxes: c.boxes.map((x, i) => (i === b ? { ...x, boxed } : x)) }));
}

type Part = 'media' | 'head' | 'buy' | 'body';
const part = (id: string, style: PdpStyle | undefined): Part | 'nav' =>
  id === BACK_ITEM || id === CRUMBS_ITEM ? 'nav' :
  id === CART_ITEM || style === 'price' || style === 'stock' || style === 'link' ? 'buy'
  : style === 'gallery' ? 'media'
  : style === 'richtext' || style === 'spec' ? 'body'
  : 'head';

/** A ready-made grid holding the given items, grouped by what they are. */
export function presetRows(preset: PdpPreset, items: string[], fields: PdpPlacement[]): PdpRow[] {
  const styleOf = new Map(fields.map(f => [f.name, f.style]));
  const of = (p: Part) => items.filter(id => part(id, styleOf.get(id)) === p);
  const [media, head, buy, body] = [of('media'), of('head'), of('buy'), of('body')];
  return [...navRow(items), ...presetBody(preset, media, head, buy, body)];
}

/** Back on the left and the breadcrumb on the right, when the items include them. */
function navRow(items: string[]): PdpRow[] {
  const back = items.includes(BACK_ITEM), crumbs = items.includes(CRUMBS_ITEM);
  if (back && crumbs) return [{ cells: [cell(50, box([BACK_ITEM])), cell(50, box([CRUMBS_ITEM], false, 'end'))] }];
  return back || crumbs ? [{ cells: [cell(100, box([back ? BACK_ITEM : CRUMBS_ITEM]))] }] : [];
}

function presetBody(preset: PdpPreset, media: string[], head: string[], buy: string[], body: string[]): PdpRow[] {
  switch (preset) {
    case 'image-right':  return [{ cells: [cell(50, box([...head, ...buy])), cell(50, box(media))] }, { cells: [cell(100, box(body))] }];
    case 'stacked':      return [{ cells: [cell(100, box(media))] }, { cells: [cell(100, box([...head, ...buy]))] }, { cells: [cell(100, box(body))] }];
    case 'three-column': return [{ cells: [cell(40, box(media)), cell(35, box([...head, ...body])), cell(25, box(buy, true))] }];
    default:             return [{ cells: [cell(50, box(media)), cell(50, box([...head, ...buy]))] }, { cells: [cell(100, box(body))] }];
  }
}

const ALIGNS = ['start', 'center', 'end'];

/**
 * A design saved before Back and the breadcrumb were components (breadcrumb on)
 * gets them as its first row, so it looks as it did.
 */
export function withNavRow(rows: PdpRow[], breadcrumb: boolean): PdpRow[] {
  if (!breadcrumb || placed(rows).some(id => id === BACK_ITEM || id === CRUMBS_ITEM)) return rows;
  return [...navRow([BACK_ITEM, CRUMBS_ITEM]), ...rows].slice(0, GRID.maxRows);
}

/** A saved cell's boxes; a cell saved before boxes (items, boxed) becomes one box. */
function savedBoxes(c: Partial<PdpCell> & { items?: string[]; boxed?: boolean }): PdpBox[] {
  const raw = Array.isArray(c.boxes) && c.boxes.length ? c.boxes : [{ items: c.items ?? [], boxed: !!c.boxed }];
  return raw.slice(0, GRID.maxBoxes);
}

/** Rows that are valid for the given ids: unknown and repeated items dropped, widths fixed. */
export function cleanRows(rows: PdpRow[] | undefined, known: Set<string>): PdpRow[] {
  const seen = new Set<string>();
  const keep = (id: string) => (known.has(id) || isPageItem(id)) && !seen.has(id) && !!seen.add(id);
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
