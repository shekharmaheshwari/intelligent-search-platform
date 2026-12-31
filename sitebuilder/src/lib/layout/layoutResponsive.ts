// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Tablet and mobile looks (product and cart pages). Desktop looks are inline styles; a row's, cell's or
 * component's tablet/mobile changes become media-query rules on its
 * data-pdp-look id, so they work on the live page and in the preview (which
 * is drawn at the device's real width). Mobile is the narrower query, after
 * tablet, so a phone gets tablet's changes unless mobile sets its own.
 */
import { declarations, lookOf, SMALLER, type LookTarget } from './layoutLook.js';
import type { LayoutLook, LayoutRow } from './layoutTypes.js';

/** What responsiveCss reads from a product or cart page design. */
export interface LookDesign { rows: LayoutRow[]; looks?: Record<string, LayoutLook> }

export const BREAKPOINT = { tablet: 1024, mobile: 640 } as const;

/** The data-pdp-look ids the renderer puts on rows, cells and components. */
export const rowLookId = (r: number) => `r${r}`;
export const cellLookId = (r: number, c: number) => `r${r}c${c}`;
export const itemLookId = (id: string) => `i:${id}`;

// Ids go inside a quoted attribute selector in a <style> tag.
const quoted = (id: string) => `"${id.replace(/[\\"]/g, '\\$&').replace(/[<>\n\r]/g, '')}"`;

function rule(id: string, look: LayoutLook | undefined, target: LookTarget): string {
  const css = look ? declarations(look, target) : [];
  return css.length ? `.isp-page [data-pdp-look=${quoted(id)}]{${css.map(d => `${d} !important`).join(';')}}` : '';
}

/** The <style> body for a design's tablet and mobile looks ('' when it has none). */
export function responsiveCss(design: LookDesign): string {
  return SMALLER.map(device => {
    const rules: string[] = [];
    design.rows.forEach((r, ri) => {
      rules.push(rule(rowLookId(ri), lookOf(r)[device], 'row'));
      r.cells.forEach((c, ci) => rules.push(rule(cellLookId(ri, ci), lookOf(c)[device], 'cell')));
    });
    for (const [id, l] of Object.entries(design.looks ?? {})) rules.push(rule(itemLookId(id), l[device], 'item'));
    const body = rules.filter(Boolean).join('');
    return body ? `@media (max-width:${BREAKPOINT[device]}px){${body}}` : '';
  }).join('');
}
