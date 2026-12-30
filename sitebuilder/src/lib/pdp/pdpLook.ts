// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * How a row, a cell or a component looks: spacing, alignment, size and
 * colours, set from its ⚙ in the builder preview. Values are numbers in a
 * range, hex colours or fixed words, so a look can only ever become these CSS
 * properties and nothing else. Mirrors PdpLook in backend/src/isp/models/pdp_design.py.
 */
import type { PdpLook } from './pdpTypes.js';

export type LookTarget = 'row' | 'cell' | 'item';
type NumKey = 'pad' | 'margin' | 'radius' | 'font_size' | 'item_width' | 'min_height' | 'gap';
type Choice = 'align' | 'valign';

interface NumSpec { key: NumKey; label: string; min: number; max: number; step: number; unit: string }
interface ColorSpec { key: 'color' | 'bg'; label: string }
interface ChoiceSpec { key: Choice; label: string; options: { value: string; label: string }[] }

export const NUMS: Record<NumKey, NumSpec> = {
  pad:        { key: 'pad',        label: 'Padding',      min: 0,  max: 120, step: 4, unit: 'px' },
  margin:     { key: 'margin',     label: 'Margin',       min: 0,  max: 120, step: 4, unit: 'px' },
  gap:        { key: 'gap',        label: 'Gap between',  min: 0,  max: 96,  step: 4, unit: 'px' },
  radius:     { key: 'radius',     label: 'Corner radius', min: 0, max: 48,  step: 2, unit: 'px' },
  font_size:  { key: 'font_size',  label: 'Text size',    min: 10, max: 72,  step: 1, unit: 'px' },
  item_width: { key: 'item_width', label: 'Width',        min: 10, max: 100, step: 5, unit: '%' },
  min_height: { key: 'min_height', label: 'Min height',   min: 0,  max: 800, step: 10, unit: 'px' },
};
export const COLORS: Record<'color' | 'bg', ColorSpec> = {
  color: { key: 'color', label: 'Text colour' },
  bg:    { key: 'bg',    label: 'Background' },
};
const SIDES = [{ value: 'start', label: 'Left' }, { value: 'center', label: 'Centre' }, { value: 'end', label: 'Right' }];
const TOPS = [{ value: 'start', label: 'Top' }, { value: 'center', label: 'Middle' }, { value: 'end', label: 'Bottom' }];
export const CHOICES: Record<Choice, ChoiceSpec> = {
  align:  { key: 'align',  label: 'Align', options: SIDES },
  valign: { key: 'valign', label: 'Vertical align', options: TOPS },
};

/** What each ⚙ offers. */
export const LOOK_FIELDS: Record<LookTarget, (NumKey | 'color' | 'bg' | Choice)[]> = {
  row:  ['pad', 'margin', 'gap', 'valign', 'min_height', 'bg', 'radius'],
  cell: ['pad', 'margin', 'valign', 'min_height', 'bg', 'color', 'radius'],
  item: ['pad', 'margin', 'align', 'item_width', 'font_size', 'color', 'bg', 'radius'],
};

const HEX = /^#(?:[0-9a-f]{3}|[0-9a-f]{6})$/i;
const LOOK_KEYS = [...Object.keys(NUMS), 'color', 'bg', 'align', 'valign'];

/** A look with only valid values, and nothing that is unset (0, '' or default). */
export function cleanLook(raw: Partial<PdpLook> | undefined): PdpLook {
  const out: PdpLook = {};
  if (!raw || typeof raw !== 'object') return out;
  for (const s of Object.values(NUMS)) {
    const v = Number(raw[s.key]);
    if (Number.isFinite(v) && v > 0) out[s.key] = Math.round(Math.min(s.max, Math.max(s.min, v)));
  }
  for (const k of ['color', 'bg'] as const) if (typeof raw[k] === 'string' && HEX.test(raw[k]!)) out[k] = raw[k];
  for (const k of ['align', 'valign'] as const) if (raw[k] === 'center' || raw[k] === 'end') out[k] = raw[k];
  return out;
}

/** The look fields of a row or cell, without its other keys. */
export function lookOf(x: object | undefined): PdpLook {
  const src = (x ?? {}) as Record<string, unknown>;
  return cleanLook(Object.fromEntries(LOOK_KEYS.filter(k => k in src).map(k => [k, src[k]])) as PdpLook);
}

/** x with its look replaced by the cleaned merge of its look and patch. */
export function withLook<T extends object>(x: T, patch: Partial<PdpLook>): T {
  const rest = Object.fromEntries(Object.entries(x).filter(([k]) => !LOOK_KEYS.includes(k))) as T;
  return { ...rest, ...cleanLook({ ...lookOf(x), ...patch }) };
}

const FLEX = { start: 'flex-start', center: 'center', end: 'flex-end' } as const;

/** Inline CSS for a look. Only built from cleaned values. */
export function lookCss(x: object | undefined, target: LookTarget): string {
  const l = lookOf(x);
  const css: string[] = [];
  if (l.pad) css.push(`padding:${l.pad}px`);
  if (l.margin) css.push(`margin:${l.margin}px`);
  if (l.gap && target === 'row') css.push(`column-gap:${l.gap}px`);
  if (l.radius) css.push(`border-radius:${l.radius}px`);
  if (l.bg) css.push(`background:${l.bg}`);
  // Field styles set their own size and colour; they read these variables first.
  if (l.color) css.push(`color:${l.color}`, `--pdp-color:${l.color}`);
  if (l.min_height) css.push(`min-height:${l.min_height}px`);
  if (l.font_size) css.push(`font-size:${l.font_size}px`, `--pdp-font-size:${l.font_size}px`);
  if (l.valign) css.push(target === 'row' ? `align-items:${FLEX[l.valign]}` : `display:flex;flex-direction:column;justify-content:${FLEX[l.valign]}`);
  if (l.align && target === 'item') css.push(`text-align:${l.align === 'end' ? 'right' : 'center'};align-self:${FLEX[l.align]}`);
  if (l.item_width && target === 'item') css.push(`width:${l.item_width}%`);
  return css.join(';');
}

/** Components' looks: only known ids, cleaned, empty ones dropped. */
export function cleanLooks(looks: Record<string, PdpLook> | undefined, known: (id: string) => boolean): Record<string, PdpLook> {
  const out: Record<string, PdpLook> = {};
  for (const [id, l] of Object.entries(looks ?? {})) {
    const c = cleanLook(l);
    if (known(id) && Object.keys(c).length) out[id] = c;
  }
  return out;
}

/** One component's look changed. */
export function setItemLook(looks: Record<string, PdpLook> | undefined, id: string, patch: Partial<PdpLook>): Record<string, PdpLook> {
  const next = { ...(looks ?? {}), [id]: cleanLook({ ...(looks?.[id] ?? {}), ...patch }) };
  if (!Object.keys(next[id]).length) delete next[id];
  return next;
}
