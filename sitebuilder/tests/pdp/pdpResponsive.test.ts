// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { cleanLook, lookCss, patchLook, shownFor, valuesFor } from '../../src/lib/pdp/pdpLook';
import { responsiveCss } from '../../src/lib/pdp/pdpResponsive';
import { setLook } from '../../src/lib/pdp/pdpGrid';
import type { PdpRow } from '../../src/lib/pdp/pdpTypes';

const rows = (): PdpRow[] => [{ cells: [{ width: 100, boxes: [{ items: ['title'], boxed: false, align: 'start' }] }] } as PdpRow];

describe('tablet and mobile looks', () => {
  it('a device change keeps 0 and start, desktop drops them', () => {
    expect(cleanLook({ pad: 0, align: 'start', mobile: { pad: 0, align: 'start' } })).toEqual({ mobile: { pad: 0, align: 'start' } });
  });

  it('patches only the chosen device and drops empty changes', () => {
    let l = patchLook({ pad: 24 }, { pad: 8 }, 'tablet');
    expect(l).toEqual({ pad: 24, tablet: { pad: 8 } });
    l = patchLook(l, { pad: undefined }, 'tablet');
    expect(l).toEqual({ pad: 24 });
  });

  it('a device shows the bigger devices under its own changes', () => {
    const l = { pad: 24, margin: 8, tablet: { pad: 12 }, mobile: { margin: 0 } };
    expect(valuesFor(l, 'desktop')).toEqual({ pad: 24, margin: 8 });
    expect(shownFor(l, 'mobile')).toEqual({ pad: 12, margin: 0 });
  });

  it('desktop inline styles ignore device changes', () => {
    expect(lookCss({ pad: 24, mobile: { pad: 0 } }, 'row')).toBe('padding:24px');
  });

  it('becomes media queries, mobile after tablet, on the look ids', () => {
    const r = setLook(setLook(rows(), 0, null, { pad: 8 }, 'tablet'), 0, 0, { min_height: 0 }, 'mobile');
    const css = responsiveCss({ rows: r, looks: { title: { mobile: { font_size: 18, align: 'start' } } } });
    expect(css).toContain('@media (max-width:1024px){.isp-page [data-pdp-look="r0"]{padding:8px !important}}');
    expect(css).toContain('[data-pdp-look="r0c0"]{min-height:0px !important}');
    expect(css).toContain('[data-pdp-look="i:title"]{font-size:18px !important;--pdp-font-size:18px !important;text-align:left !important');
    expect(css.indexOf('max-width:640px')).toBeGreaterThan(css.indexOf('max-width:1024px'));
  });

  it('mobile width 0 resets a desktop width to automatic', () => {
    const l = patchLook({ item_width: 50 }, { item_width: 0 }, 'mobile');
    expect(l).toEqual({ item_width: 50, mobile: { item_width: 0 } });
    expect(responsiveCss({ rows: [], looks: { title: l } })).toContain('[data-pdp-look="i:title"]{width:auto !important}');
    expect(cleanLook({ item_width: 0 })).toEqual({});
  });

  it('has nothing to add without device changes, and quotes odd ids', () => {
    expect(responsiveCss({ rows: rows(), looks: { title: { pad: 8 } } })).toBe('');
    expect(responsiveCss({ rows: [], looks: { 'a"</style>': { tablet: { pad: 4 } } } })).not.toContain('</style>');
  });
});
