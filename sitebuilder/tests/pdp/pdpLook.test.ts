// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/svelte';
import { cleanLook, cleanLooks, lookCss, lookOf, setItemLook, withLook } from '../../src/lib/pdp/pdpLook';

describe('looks', () => {
  it('keeps only valid values: numbers in range, hex colours, known words', () => {
    expect(cleanLook({ pad: 500, margin: -3, font_size: 4, color: '#abc', bg: 'red;position:fixed', align: 'end', valign: 'sideways' as never }))
      .toEqual({ pad: 120, font_size: 10, color: '#abc', align: 'end' });
    expect(cleanLook({ bg: 'url(x)' as never, item_width: 0 })).toEqual({});
  });

  it('becomes inline CSS only from those values, per target', () => {
    expect(lookCss({ pad: 16, bg: '#fff', gap: 8, valign: 'center' }, 'row')).toBe('padding:16px;column-gap:8px;background:#fff;align-items:center');
    expect(lookCss({ align: 'center', item_width: 50, font_size: 20 }, 'item')).toBe('font-size:20px;--pdp-font-size:20px;text-align:center;align-self:center;width:50%');
    expect(lookCss({ align: 'center', item_width: 50 }, 'cell')).toBe('');            // item-only settings
    expect(lookCss({ bg: 'red;x:y' } as never, 'row')).toBe('');
  });

  it('changes a row or cell look without touching its other keys (a cell width is its column, not a look)', () => {
    const cell = { width: 50, boxes: [], pad: 8 };
    expect(withLook(cell, { pad: 0, radius: 6 })).toEqual({ width: 50, boxes: [], radius: 6 });
    expect(lookOf(cell)).toEqual({ pad: 8 });
  });

  it('keeps component looks only for known ids, and drops empty ones', () => {
    expect(cleanLooks({ title: { pad: 4 }, ghost: { pad: 4 }, price: { pad: 0 } }, id => id !== 'ghost')).toEqual({ title: { pad: 4 } });
    expect(setItemLook({ title: { pad: 4 } }, 'title', { pad: 0 })).toEqual({});
    expect(setItemLook(undefined, '@cart', { item_width: 60 })).toEqual({ '@cart': { item_width: 60 } });
  });
});

const setLookFor = vi.fn();
vi.mock('../../src/lib/pdp/pdpController.js', () => ({ setLookFor: (...a: unknown[]) => setLookFor(...a) }));

describe('settings window', () => {
  beforeEach(() => setLookFor.mockReset());

  it('opens for what a ⚙ picked, changes it, resets it, and closes', async () => {
    const { pdpLookTarget } = await import('../../src/lib/pdp/pdpStore');
    const { config } = await import('../../src/lib/stores/builderStore');
    const { defaultPageConfig } = await import('../../src/lib/types');
    const PdpLookModal = (await import('../../src/components/builder/pdp/PdpLookModal.svelte')).default;
    config.set({ ...defaultPageConfig(), index_id: 'i1',
      pdp: { enabled: true, fields: [{ name: 'title', style: 'heading', label: '' }], rows: [{ cells: [{ width: 100, boxes: [{ items: ['title'], boxed: false }] }] }],
             breadcrumb: false, sticky_cart: false, header: true, footer: true } });
    render(PdpLookModal);
    expect(screen.queryByRole('dialog')).toBeNull();
    pdpLookTarget.set({ kind: 'item', id: '@cart' });
    await new Promise(r => setTimeout(r, 0));
    expect(screen.getByRole('dialog', { name: /Add to cart settings/ })).toBeTruthy();
    await fireEvent.change(screen.getByRole('spinbutton', { name: /^Width/ }), { target: { value: '60' } });
    expect(setLookFor).toHaveBeenLastCalledWith({ kind: 'item', id: '@cart' }, { item_width: 60 }, 'desktop');
    await fireEvent.click(screen.getByRole('button', { name: 'Centre' }));
    expect(setLookFor).toHaveBeenLastCalledWith({ kind: 'item', id: '@cart' }, { align: 'center' }, 'desktop');
    await fireEvent.click(screen.getByRole('button', { name: 'Reset to theme' }));
    expect(Object.values(setLookFor.mock.lastCall![1])).toEqual(Array(8).fill(undefined));
    await fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('a Mobile tab changes only mobile, keeps Left as a value, and shows the preview at that size', async () => {
    const { pdpLookTarget } = await import('../../src/lib/pdp/pdpStore');
    const { device } = await import('../../src/lib/stores/previewStore');
    const { get } = await import('svelte/store');
    const PdpLookModal = (await import('../../src/components/builder/pdp/PdpLookModal.svelte')).default;
    render(PdpLookModal);
    pdpLookTarget.set({ kind: 'item', id: '@cart' });
    await new Promise(r => setTimeout(r, 0));
    await fireEvent.click(screen.getByRole('tab', { name: 'Mobile' }));
    expect(get(device)).toBe('mobile');
    await fireEvent.click(screen.getByRole('button', { name: 'Left' }));
    expect(setLookFor).toHaveBeenLastCalledWith({ kind: 'item', id: '@cart' }, { align: 'start' }, 'mobile');
    expect(screen.getByRole('button', { name: 'Same as tablet' })).toBeTruthy();
    device.set('desktop');
    pdpLookTarget.set(null);
  });
});
