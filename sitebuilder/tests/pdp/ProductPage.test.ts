// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/svelte';
import ProductPage from '../../src/components/renderer/pdp/ProductPage.svelte';
import { defaultDesign, mergeDesign } from '../../src/lib/pdp/pdpDesign';
import type { PdpDesign } from '../../src/lib/pdp/pdpTypes';

const SOURCE = [
  { name: 'images', label: 'Images', type: 'list' },
  { name: 'title', label: 'Name', type: 'text' },
  { name: 'price', label: 'Price', type: 'number' },
  { name: 'in_stock', label: 'Stock', type: 'bool' },
  { name: 'description', label: 'About this product', type: 'text' },
  { name: 'material', label: 'Material', type: 'text' },
  { name: 'url', label: 'Store link', type: 'text' },
];
const PRODUCT = {
  id: 'gp-1', title: 'Blue planter', price: 24.99, in_stock: false,
  images: ['https://cdn.test/a.jpg', 'https://cdn.test/b.jpg'],
  description: 'Hand-glazed stoneware.', material: 'Stoneware', url: 'javascript:alert(1)',
};
const LABELS = Object.fromEntries(SOURCE.map(f => [f.name, f.label]));
const design = (over: Partial<PdpDesign> = {}): PdpDesign => ({ ...mergeDesign(defaultDesign(), SOURCE), ...over });
const cells = (c: HTMLElement) => Array.from(c.querySelectorAll('.pdp-cell')) as HTMLElement[];

describe('ProductPage', () => {
  it('draws the grid: image left, title and buying right, details below', () => {
    const { container } = render(ProductPage, { product: PRODUCT, labels: LABELS, design: design(), indexId: 'i1' });
    const rows = container.querySelectorAll('.pdp-row');
    expect(rows).toHaveLength(3);
    expect((rows[1] as HTMLElement).style.gridTemplateColumns).toBe('50fr 50fr');
    const [, crumbs, media, side, details] = cells(container);
    expect(crumbs.querySelector('.align-end nav[aria-label="Breadcrumb"]')).toBeTruthy();
    expect(media.querySelectorAll('img').length).toBe(3);                 // main image + 2 thumbnails
    expect(screen.getByRole('heading', { level: 1, name: 'Blue planter' })).toBeTruthy();
    expect(side.textContent).toContain('$24.99');
    expect(side.textContent).toContain('Out of stock');
    expect(details.querySelector('h2')?.textContent).toBe('About this product');
    expect(screen.getByRole('row', { name: /Material Stoneware/ })).toBeTruthy();
  });

  it('disables Add to cart when out of stock, and leaves it out when the page has no cart', () => {
    render(ProductPage, { product: PRODUCT, labels: LABELS, design: design(), indexId: 'i1', pageId: 'p1' });
    expect((screen.getByRole('button', { name: 'Add to cart' }) as HTMLButtonElement).disabled).toBe(true);
    const none = render(ProductPage, { product: PRODUCT, labels: LABELS, design: design(), indexId: 'i1', cart: false });
    expect(none.container.querySelector('.add-cart')).toBeNull();
  });

  it('never renders unsafe links', () => {
    const { container } = render(ProductPage, { product: PRODUCT, labels: {}, design: design(), indexId: 'i1' });
    expect(container.querySelector('a[href^="javascript"]')).toBeNull();
  });

  it('leaves out unplaced fields and fields the product has no value for', () => {
    const d = design();
    const rows = d.rows.map(r => ({ cells: r.cells.map(c => ({ ...c, boxes: c.boxes.map(b => ({ ...b, items: b.items.filter(i => i !== 'material') })) })) }));
    const { container } = render(ProductPage, { product: { ...PRODUCT, description: '' }, labels: LABELS, design: { ...d, rows }, indexId: 'i1' });
    expect(container.textContent).not.toContain('Stoneware');
    expect(container.textContent).not.toContain('About this product');
  });

  it('puts any field in any cell, with page labels over ISP labels', () => {
    const d = design();
    const fields = d.fields.map(p => (p.name === 'material' ? { ...p, style: 'text' as const, label: 'Made of' } : p));
    const rows = [{ cells: [{ width: 30, boxes: [{ items: ['material'], boxed: true }] }, { width: 70, boxes: [{ items: ['title'], boxed: false }] }] }];
    const { container } = render(ProductPage, { product: PRODUCT, labels: { material: 'Material' }, design: { ...d, fields, rows }, indexId: 'i1' });
    const [first] = cells(container);
    expect(first.querySelector('.pdp-box')!.classList.contains('boxed')).toBe(true);
    expect(first.textContent).toContain('Stoneware');
    expect((container.querySelector('.pdp-row') as HTMLElement).style.gridTemplateColumns).toBe('30fr 70fr');
  });

  it('shows a live-looking Add to cart in the builder preview (no page id)', () => {
    render(ProductPage, { product: { ...PRODUCT, in_stock: true }, labels: LABELS, design: design(), indexId: 'i1' });
    expect((screen.getByRole('button', { name: 'Add to cart' }) as HTMLButtonElement).disabled).toBe(false);
  });

  it('only offers dragging and resizing in the builder preview', () => {
    const live = render(ProductPage, { product: PRODUCT, labels: LABELS, design: design(), indexId: 'i1' });
    expect(live.container.querySelector('[draggable="true"]')).toBeNull();
    expect(live.container.querySelector('[role="slider"]')).toBeNull();
    live.unmount();
    const edit = render(ProductPage, { product: PRODUCT, labels: LABELS, design: design(), indexId: 'i1', editable: true });
    expect(edit.container.querySelectorAll('[draggable="true"]').length).toBeGreaterThan(4);
    expect(screen.getAllByRole('slider', { name: 'Column width' })).toHaveLength(2);    // Back | breadcrumb, image | details
  });

  it('reports a keyboard resize as an edit', async () => {
    const { component } = render(ProductPage, { product: PRODUCT, labels: LABELS, design: design(), indexId: 'i1', editable: true });
    const edits: unknown[] = [];
    component.$on('edit', (e: CustomEvent) => edits.push(e.detail));
    await fireEvent.keyDown(screen.getAllByRole('slider', { name: 'Column width' })[1], { key: 'ArrowRight' });
    expect(edits).toEqual([{ kind: 'width', row: 1, cell: 0, width: 55 }]);
  });

  it('draws Back and the breadcrumb wherever they are placed, e.g. one under the other', () => {
    const rows = [{ cells: [{ width: 100, boxes: [{ items: ['@back', '@crumbs'], boxed: false }] }] }];
    const { container } = render(ProductPage, { product: PRODUCT, labels: LABELS, design: { ...design(), rows }, indexId: 'i1',
      backHref: '/p/pg?tab=t', crumbs: [{ label: 'Store', href: '/p/pg' }] });
    const items = Array.from(container.querySelectorAll('.pdp-item'));
    expect(items.map(i => i.textContent?.replace(/\s+/g, ' ').trim())).toEqual(['← Back', 'Store Blue planter']);
    expect(screen.getByRole('link', { name: '← Back' }).getAttribute('href')).toBe('/p/pg?tab=t');
  });

  it('applies row and cell padding and margin', () => {
    const rows = [{ pad: 16, margin: 8, cells: [{ width: 100, pad: 24, boxes: [{ items: ['title'], boxed: false }] }] }];
    const { container } = render(ProductPage, { product: PRODUCT, labels: LABELS, design: { ...design(), rows }, indexId: 'i1' });
    const row = container.querySelector('.pdp-row') as HTMLElement;
    expect([row.style.padding, row.style.margin]).toEqual(['16px', '8px']);
    expect((container.querySelector('.pdp-slot') as HTMLElement).style.padding).toBe('24px');
  });

  it('⚙ on a row, a cell and a component asks to open its settings; looks are applied', async () => {
    const rows = [{ bg: '#fafafa', cells: [{ width: 100, radius: 8, boxes: [{ items: ['title'], boxed: false }] }] }];
    const { component, container } = render(ProductPage, { product: PRODUCT, labels: LABELS, design: { ...design(), rows, looks: { title: { font_size: 40 } } }, indexId: 'i1', editable: true });
    const edits: unknown[] = [];
    component.$on('edit', (e: CustomEvent) => edits.push(e.detail));
    await fireEvent.click(screen.getByRole('button', { name: 'Settings for row 1' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Settings for row 1, cell 1' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Settings for Name' }));
    expect(edits).toEqual([
      { kind: 'settings', target: { kind: 'row', row: 0 } },
      { kind: 'settings', target: { kind: 'cell', row: 0, cell: 0 } },
      { kind: 'settings', target: { kind: 'item', id: 'title' } },
    ]);
    expect((container.querySelector('.pdp-row') as HTMLElement).style.background).toContain('250, 250, 250');
    expect((container.querySelector('.pdp-slot') as HTMLElement).style.borderRadius).toBe('8px');
    expect((container.querySelector('.pdp-item') as HTMLElement).style.fontSize).toBe('40px');
  });

  it('restyles a component when its look changes after the page is drawn', async () => {
    const rows = [{ cells: [{ width: 100, boxes: [{ items: ['title'], boxed: false }] }] }];
    const { component, container } = render(ProductPage, { product: PRODUCT, labels: LABELS, design: { ...design(), rows }, indexId: 'i1' });
    expect((container.querySelector('.pdp-item') as HTMLElement).style.fontSize).toBe('');
    await component.$set({ design: { ...design(), rows, looks: { title: { font_size: 30 } } } });
    expect((container.querySelector('.pdp-item') as HTMLElement).style.fontSize).toBe('30px');
  });

  it('stacks the boxes of a cell top to bottom, each with its own card look', () => {
    const d = design();
    const rows = [{ cells: [{ width: 100, boxes: [{ items: ['title'], boxed: false }, { items: ['material'], boxed: true }] }] }];
    const { container } = render(ProductPage, { product: PRODUCT, labels: LABELS, design: { ...d, rows }, indexId: 'i1' });
    const boxes = Array.from(cells(container)[0].querySelectorAll('.pdp-box'));
    expect(boxes.map(b => [b.textContent?.includes('Blue planter'), b.classList.contains('boxed')])).toEqual([[true, false], [false, true]]);
  });

  it('✕ on an item takes it off the page, but only while editing', async () => {
    const live = render(ProductPage, { product: PRODUCT, labels: LABELS, design: design(), indexId: 'i1' });
    expect(live.container.querySelector('.pdp-x')).toBeNull();
    live.unmount();
    const { component } = render(ProductPage, { product: PRODUCT, labels: LABELS, design: design(), indexId: 'i1', editable: true });
    const edits: unknown[] = [];
    component.$on('edit', (e: CustomEvent) => edits.push(e.detail));
    await fireEvent.click(screen.getByRole('button', { name: 'Remove Add to cart' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Remove image gallery' }));
    expect(edits).toEqual([{ kind: 'remove', id: '@cart' }, { kind: 'remove', id: 'images' }]);
  });

  it('shows the trail to the product and a way back', () => {
    render(ProductPage, { product: PRODUCT, labels: LABELS, design: design(), indexId: 'i1', backHref: '/p/pg?tab=tech',
      crumbs: [{ label: 'Store', href: '/p/pg' }, { label: 'Tech', href: '/p/pg?tab=tech' }] });
    const nav = screen.getByRole('navigation', { name: 'Breadcrumb' });
    expect(Array.from(nav.querySelectorAll('li')).map(li => li.textContent?.trim())).toEqual(['Store', 'Tech', 'Blue planter']);
    expect(screen.getByRole('link', { name: 'Tech' }).getAttribute('href')).toBe('/p/pg?tab=tech');
    expect(screen.getByRole('link', { name: '← Back' }).getAttribute('href')).toBe('/p/pg?tab=tech');
  });
});
