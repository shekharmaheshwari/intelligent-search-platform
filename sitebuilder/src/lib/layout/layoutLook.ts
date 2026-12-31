// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * How a row, a cell or a component looks: spacing, alignment, size and
 * colours, set from its ⚙ in the builder preview (product and cart pages). Values are numbers in a
 * range, hex colours or fixed words, so a look can only ever become these CSS
 * properties and nothing else. Mirrors PdpLook in backend/src/isp/models/pdp_design.py.
 */
import type { LayoutLook } from './layoutTypes.js';

export type LookTarget = 'row' | 'cell' | 'item';
/** Desktop is the look itself; tablet and mobile change parts of it (layoutResponsive.ts). */
export type LookDevice = 'desktop' | 'tablet' | 'mobile';
export const SMALLER: Exclude<LookDevice, 'desktop'>[] = ['tablet', 'mobile'];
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
/** Number fields whose 0 on tablet/mobile means automatic, though their range starts higher. */
const ZERO_IS_AUTO = new Set<NumKey>(['item_width']);
const VALUE_KEYS = [...Object.keys(NUMS), 'color', 'bg', 'align', 'valign'];
const LOOK_KEYS = [...VALUE_KEYS, ...SMALLER];

/**
 * Only valid values. On desktop nothing that is unset (0, '' or default); a
 * tablet/mobile change keeps 0 and 'start', so it can turn a desktop value off.
 */
function cleanValues(raw: Partial<LayoutLook>, change: boolean): LayoutLook {
  const out: LayoutLook = {};
  for (const s of Object.values(NUMS)) {
    if (raw[s.key] === undefined || raw[s.key] === null) continue;
    const v = Number(raw[s.key]);
    if (!Number.isFinite(v) || (v <= 0 && !(change && (s.min === 0 || ZERO_IS_AUTO.has(s.key))))) continue;
    // On a device, width 0 is "automatic" (width:auto), not the 10% minimum.
    out[s.key] = v <= 0 ? 0 : Math.round(Math.min(s.max, Math.max(s.min, v)));
  }
  for (const k of ['color', 'bg'] as const) if (typeof raw[k] === 'string' && HEX.test(raw[k]!)) out[k] = raw[k];
  for (const k of ['align', 'valign'] as const) {
    if (raw[k] === 'center' || raw[k] === 'end' || (change && raw[k] === 'start')) out[k] = raw[k];
  }
  return out;
}

/** A look with only valid values, and its tablet/mobile changes (dropped when empty). */
export function cleanLook(raw: Partial<LayoutLook> | undefined): LayoutLook {
  if (!raw || typeof raw !== 'object') return {};
  const out = cleanValues(raw, false);
  for (const d of SMALLER) {
    const c = raw[d] && typeof raw[d] === 'object' ? cleanValues(raw[d]!, true) : {};
    if (Object.keys(c).length) out[d] = c;
  }
  return out;
}

/** The look patched on one device: desktop values, or that device's changes. */
export function patchLook(look: LayoutLook, patch: Partial<LayoutLook>, device: LookDevice = 'desktop'): LayoutLook {
  if (device === 'desktop') return cleanLook({ ...look, ...patch });
  return cleanLook({ ...look, [device]: { ...(look[device] ?? {}), ...patch } });
}

/** What a device sets itself (desktop: the look's own values). */
export function valuesFor(look: LayoutLook, device: LookDevice): LayoutLook {
  if (device !== 'desktop') return look[device] ?? {};
  const { tablet: _t, mobile: _m, ...own } = look;
  return own;
}

/** What a device shows: desktop, then tablet, then mobile, each over the last. */
export function shownFor(look: LayoutLook, device: LookDevice): LayoutLook {
  const own = valuesFor(look, 'desktop');
  if (device === 'desktop') return own;
  const tablet = { ...own, ...look.tablet };
  return device === 'tablet' ? tablet : { ...tablet, ...look.mobile };
}

/** The look fields of a row or cell, without its other keys. */
export function lookOf(x: object | undefined): LayoutLook {
  const src = (x ?? {}) as Record<string, unknown>;
  return cleanLook(Object.fromEntries(LOOK_KEYS.filter(k => k in src).map(k => [k, src[k]])) as LayoutLook);
}

/** x with its look patched on one device. */
export function withLook<T extends object>(x: T, patch: Partial<LayoutLook>, device: LookDevice = 'desktop'): T {
  const rest = Object.fromEntries(Object.entries(x).filter(([k]) => !LOOK_KEYS.includes(k))) as T;
  return { ...rest, ...patchLook(lookOf(x), patch, device) };
}

const FLEX = { start: 'flex-start', center: 'center', end: 'flex-end' } as const;

const TEXT = { start: 'left', center: 'center', end: 'right' } as const;

/** CSS declarations for cleaned values (a device's changes included, so 0 counts). */
export function declarations(l: LayoutLook, target: LookTarget): string[] {
  const has = (k: keyof LayoutLook) => l[k] !== undefined;
  const css: string[] = [];
  if (has('pad')) css.push(`padding:${l.pad}px`);
  if (has('margin')) css.push(`margin:${l.margin}px`);
  if (has('gap') && target === 'row') css.push(`column-gap:${l.gap}px`);
  if (has('radius')) css.push(`border-radius:${l.radius}px`);
  if (l.bg) css.push(`background:${l.bg}`);
  // Field styles set their own size and colour; they read these variables first.
  if (l.color) css.push(`color:${l.color}`, `--pdp-color:${l.color}`);
  if (has('min_height')) css.push(`min-height:${l.min_height}px`);
  if (l.font_size) css.push(`font-size:${l.font_size}px`, `--pdp-font-size:${l.font_size}px`);
  if (l.valign) css.push(...(target === 'row' ? [`align-items:${FLEX[l.valign]}`] : ['display:flex', 'flex-direction:column', `justify-content:${FLEX[l.valign]}`]));
  if (l.align && target === 'item') css.push(`text-align:${TEXT[l.align]}`, `align-self:${FLEX[l.align]}`);
  if (has('item_width') && target === 'item') css.push(l.item_width ? `width:${l.item_width}%` : 'width:auto');
  return css;
}

/** Inline CSS for a look on desktop. Only built from cleaned values. */
export function lookCss(x: object | undefined, target: LookTarget): string {
  return declarations(valuesFor(lookOf(x), 'desktop'), target).join(';');
}

/** Components' looks: only known ids, cleaned, empty ones dropped. */
export function cleanLooks(looks: Record<string, LayoutLook> | undefined, known: (id: string) => boolean): Record<string, LayoutLook> {
  const out: Record<string, LayoutLook> = {};
  for (const [id, l] of Object.entries(looks ?? {})) {
    const c = cleanLook(l);
    if (known(id) && Object.keys(c).length) out[id] = c;
  }
  return out;
}

/** One component's look changed. */
export function setItemLook(looks: Record<string, LayoutLook> | undefined, id: string, patch: Partial<LayoutLook>,
                            device: LookDevice = 'desktop'): Record<string, LayoutLook> {
  const next = { ...(looks ?? {}), [id]: patchLook(looks?.[id] ?? {}, patch, device) };
  if (!Object.keys(next[id]).length) delete next[id];
  return next;
}
