// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/svelte';
import PdpComponentPalette from '../../src/components/builder/pdp/PdpComponentPalette.svelte';
import { paletteItems } from '../../src/lib/pdp/pdpPalette';
import { CART_ITEM, type PdpDesign } from '../../src/lib/pdp/pdpTypes';

const setRows = vi.fn();
const setFields = vi.fn();
vi.mock('../../src/lib/pdp/pdpController.js', () => ({
  setRows: (r: unknown) => setRows(r), setFields: (f: unknown) => setFields(f),
}));

const design: PdpDesign = {
  enabled: true, breadcrumb: false, sticky_cart: false,
  fields: [{ name: 'title', style: 'heading', label: '' }, { name: 'price', style: 'price', label: 'Cost' }],
  rows: [{ cells: [{ width: 100, boxes: [{ items: ['title'], boxed: false }] }] }],
};
const chip = (t: string) => screen.getByText(t).closest('.chip') as HTMLElement;

describe('component palette', () => {
  beforeEach(() => { setRows.mockReset(); setFields.mockReset(); });

  it('lists every field, Back, the breadcrumb and the cart, marking the placed ones', () => {
    const items = paletteItems(design, { title: 'Name' });
    expect(items.map(i => [i.id, i.label, i.placed])).toEqual([
      ['title', 'Name', true], ['price', 'Cost', false],
      ['@back', 'Back link', false], ['@crumbs', 'Breadcrumb', false], [CART_ITEM, 'Add to cart', false],
    ]);
  });

  it('only lets unplaced components be dragged in', () => {
    render(PdpComponentPalette, { design, labels: { title: 'Name' } });
    expect(chip('Name').draggable).toBe(false);
    expect(chip('Name').dataset.placed).toBe('true');
    expect(chip('Cost').draggable).toBe(true);
    expect(screen.getByText('4 to place')).toBeTruthy();
  });

  it('+ places a component and ✕ takes it off', async () => {
    render(PdpComponentPalette, { design, labels: { title: 'Name' } });
    await fireEvent.click(screen.getByLabelText('Add Cost'));
    expect(setRows).toHaveBeenLastCalledWith([{ cells: [{ width: 100, boxes: [{ items: ['title', 'price'], boxed: false }] }] }]);
    await fireEvent.click(screen.getByLabelText('Remove Name'));
    expect(setRows).toHaveBeenLastCalledWith([{ cells: [{ width: 100, boxes: [{ items: [], boxed: false }] }] }]);
  });

  it('Aa on a placed field opens its style and label', async () => {
    render(PdpComponentPalette, { design, labels: { title: 'Name' } });
    await fireEvent.click(screen.getByLabelText('Style Name'));
    await fireEvent.change(screen.getByLabelText('Style for title'), { target: { value: 'text' } });
    expect(setFields).toHaveBeenLastCalledWith([{ name: 'title', style: 'text', label: '' }, design.fields[1]]);
  });
});
