// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Svelte actions for arranging the product page in the builder preview:
 * drag anything to any grid cell, and resize cells. They only report what was dropped where; the design rules
 * (pdpDesign.ts) decide the result.
 */
export type DragKind = 'field';

const mime = (kind: DragKind) => `application/x-isp-pdp-${kind}`;
const attr = (kind: DragKind) => `data-drag-${kind}`;

interface DragOpts { kind: DragKind; id: string; on: boolean }

/** Make an element draggable as a grid item. */
export function dragItem(node: HTMLElement, opts: DragOpts) {
  let o = opts;
  const start = (e: DragEvent) => {
    if (!o.on || !e.dataTransfer) return;
    e.stopPropagation();
    e.dataTransfer.setData(mime(o.kind), o.id);
    e.dataTransfer.effectAllowed = 'move';
    node.classList.add('pdp-dragging');
  };
  const end = () => node.classList.remove('pdp-dragging');
  const apply = () => { node.draggable = o.on; node.setAttribute(attr(o.kind), o.id); };
  apply();
  node.addEventListener('dragstart', start);
  node.addEventListener('dragend', end);
  return {
    update(next: DragOpts) { o = next; apply(); },
    destroy() { node.removeEventListener('dragstart', start); node.removeEventListener('dragend', end); },
  };
}

interface DropOpts { kind: DragKind; on: boolean; onDrop: (id: string, before: string | null) => void }

/** The item the drop lands before: the first one whose middle is below the pointer. */
export function dropBefore(node: HTMLElement, kind: DragKind, y: number, dragged: string): string | null {
  const items = Array.from(node.querySelectorAll<HTMLElement>(`[${attr(kind)}]`))
    .filter(el => el.getAttribute(attr(kind)) !== dragged);
  for (const el of items) {
    const r = el.getBoundingClientRect();
    if (y < r.top + r.height / 2) return el.getAttribute(attr(kind));
  }
  return null;
}

/** Accept drops of one kind; other kinds pass through to outer targets. */
export function dropTarget(node: HTMLElement, opts: DropOpts) {
  let o = opts;
  const ours = (e: DragEvent) => o.on && !!e.dataTransfer?.types.includes(mime(o.kind));
  const over = (e: DragEvent) => {
    if (!ours(e)) return;
    e.preventDefault(); e.stopPropagation();
    if (e.dataTransfer) e.dataTransfer.dropEffect = 'move';
    node.classList.add('pdp-drop');
  };
  const leave = (e: DragEvent) => { if (!node.contains(e.relatedTarget as Node)) node.classList.remove('pdp-drop'); };
  const drop = (e: DragEvent) => {
    node.classList.remove('pdp-drop');
    if (!ours(e) || !e.dataTransfer) return;
    e.preventDefault(); e.stopPropagation();
    const id = e.dataTransfer.getData(mime(o.kind));
    if (id) o.onDrop(id, dropBefore(node, o.kind, e.clientY, id));
  };
  node.addEventListener('dragover', over);
  node.addEventListener('dragleave', leave);
  node.addEventListener('drop', drop);
  return {
    update(next: DropOpts) { o = next; },
    destroy() {
      node.removeEventListener('dragover', over);
      node.removeEventListener('dragleave', leave);
      node.removeEventListener('drop', drop);
    },
  };
}

interface ResizeOpts { row: () => HTMLElement | null; reversed: boolean; onLive: (pct: number) => void; onDone: (pct: number) => void }

/** Where a pointer at x is, in % of the row. */
export function widthAt(x: number, left: number, width: number, reversed: boolean): number {
  const pct = width > 0 ? ((x - left) / width) * 100 : 50;
  return reversed ? 100 - pct : pct;
}

/** Drag a handle to resize a cell; the caller clamps and keeps the width. */
export function resizer(node: HTMLElement, opts: ResizeOpts) {
  let o = opts;
  let last: number | null = null;
  const pct = (e: PointerEvent) => {
    const r = o.row()?.getBoundingClientRect();
    return r ? widthAt(e.clientX, r.left, r.width, o.reversed) : 50;
  };
  const move = (e: PointerEvent) => { last = pct(e); o.onLive(last); };
  const up = () => {
    node.removeEventListener('pointermove', move);
    node.removeEventListener('pointerup', up);
    node.removeEventListener('pointercancel', up);
    if (last !== null) o.onDone(last);
    last = null;
  };
  const down = (e: PointerEvent) => {
    e.preventDefault();
    node.setPointerCapture?.(e.pointerId);
    node.addEventListener('pointermove', move);
    node.addEventListener('pointerup', up);
    node.addEventListener('pointercancel', up);
  };
  node.addEventListener('pointerdown', down);
  return {
    update(next: ResizeOpts) { o = next; },
    destroy() { node.removeEventListener('pointerdown', down); up(); },
  };
}
