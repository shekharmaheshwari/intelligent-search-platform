// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { defaultDesign, designFor, designIndexId, guessStyle, labelOf, mergeDesign, setLabel, setStyle, showItem, withDesign } from '../../src/lib/pdp/pdpDesign';
import { asList, asText, images, isTrue, safeLink } from '../../src/lib/pdp/pdpValues';
import { cellBlocks } from '../../src/lib/pdp/pdpBlocks';
import { dragItem, dropBefore, widthAt } from '../../src/lib/pdp/pdpDnd';
import { defaultPageConfig } from '../../src/lib/types';
import { BACK_ITEM, CART_ITEM, CRUMBS_ITEM, type PdpPlacement, type PdpSourceField } from '../../src/lib/pdp/pdpTypes';

const SRC: PdpSourceField[] = [
  { name: 'images', label: 'Images', type: 'list' },
  { name: 'title', label: 'Name', type: 'text' },
  { name: 'brand', label: 'Brand', type: 'text' },
  { name: 'price', label: 'Price', type: 'number' },
  { name: 'description', label: 'About', type: 'text' },
  { name: 'material', label: 'Material', type: 'text' },
];
const fresh = () => mergeDesign(defaultDesign(), SRC);

describe('designing from ISP fields', () => {
  it('guesses a style from common field names', () => {
    expect(SRC.map(guessStyle)).toEqual(['gallery', 'heading', 'badge', 'price', 'richtext', 'spec']);
    expect(guessStyle({ name: 'features', label: '', type: 'list' })).toBe('list');
  });

  it('lays a new design out: image left, title and buying right, details below', () => {
    const d = fresh();
    expect(d.rows.map(r => r.cells.map(c => c.width))).toEqual([[50, 50], [50, 50], [100]]);
    expect(d.rows[0].cells.map(c => c.boxes[0])).toEqual([{ items: [BACK_ITEM], boxed: false }, { items: [CRUMBS_ITEM], boxed: false, align: 'end' }]);
    expect(d.rows[1].cells[0].boxes[0].items).toEqual(['images']);
    expect(d.rows[1].cells[1].boxes[0].items).toEqual(['title', 'brand', 'price', CART_ITEM]);
    expect(d.rows[2].cells[0].boxes[0].items).toEqual(['description', 'material']);
    expect(d.breadcrumb).toBe(false);
  });

  it('keeps the saved grid, drops fields ISP stopped returning, adds new ones unplaced', () => {
    const d = fresh();
    const next = mergeDesign(d, [...SRC.filter(f => f.name !== 'material'), { name: 'colour', label: '', type: 'text' }]);
    expect(next.fields.map(f => f.name)).toContain('colour');
    expect(next.fields.map(f => f.name)).not.toContain('material');
    expect(next.rows[2].cells[0].boxes[0].items).toEqual(['description']);
    expect(next.rows.flatMap(r => r.cells.flatMap(c => c.boxes.flatMap(b => b.items)))).not.toContain('colour');
  });

  it('gives a design saved before the grid the default layout', () => {
    const old = { ...fresh(), rows: [] };
    expect(mergeDesign(old, SRC).rows).toEqual(fresh().rows);
    expect(designFor({ ...defaultPageConfig(), index_id: 'i1', pdp: old }, 'i1').rows).toEqual(fresh().rows);
  });

  it('gives a design saved before Back and the breadcrumb were components a first row for them, once', () => {
    const rows = [{ cells: [{ width: 100, boxes: [{ items: ['title'], boxed: false }] }] }];
    const old = { ...fresh(), rows, breadcrumb: true };
    const cfg = (pdp: typeof old) => ({ ...defaultPageConfig(), index_id: 'i1', pdp });
    const now = designFor(cfg(old), 'i1');
    expect(now.rows.map(r => r.cells.map(c => c.boxes[0].items))).toEqual([[[BACK_ITEM], [CRUMBS_ITEM]], [['title']]]);
    expect(now.breadcrumb).toBe(false);
    expect(designFor(cfg(now), 'i1').rows).toEqual(now.rows);                 // saved again: not added twice
    expect(designFor(cfg({ ...old, breadcrumb: false }), 'i1').rows).toEqual(rows);  // it was off: stays off
    expect(mergeDesign(old, SRC).rows[0].cells[0].boxes[0].items).toEqual([BACK_ITEM]);
  });

  it('restyles, renames and shows a field', () => {
    const d = fresh();
    expect(setStyle(d.fields, 'material', 'text').find(f => f.name === 'material')!.style).toBe('text');
    expect(setLabel(d.fields, 'title', 'x'.repeat(80)).find(f => f.name === 'title')!.label).toHaveLength(60);
    expect(showItem([], 'title')).toEqual([{ cells: [{ width: 100, boxes: [{ items: ['title'], boxed: false }] }] }]);
    expect(showItem(d.rows, 'colour')[1].cells[1].boxes[0].items.at(-1)).toBe('colour');     // not in the Back | breadcrumb row
  });

  it('labels: page override, then ISP label, then the field name', () => {
    const p: PdpPlacement = { name: 'title', style: 'heading', label: '' };
    expect(labelOf({ ...p, label: 'Product' }, { title: 'Name' })).toBe('Product');
    expect(labelOf(p, { title: 'Name' })).toBe('Name');
    expect(labelOf(p, {})).toBe('title');
  });
});

describe('where a design is stored', () => {
  const d = { ...defaultDesign(), enabled: true };

  it('on the page for an index page', () => {
    const c = withDesign({ ...defaultPageConfig(), index_id: 'i1' }, 'i1', d);
    expect(c.pdp).toEqual(d);
    expect(designFor(c, 'i1').enabled).toBe(true);
    expect(designFor({ ...defaultPageConfig(), index_id: 'i1' }, 'i1')).toEqual(defaultDesign());
  });

  it('per source tab on a pipeline page, keeping the tab’s other settings', () => {
    const start = { ...defaultPageConfig(), pipeline_id: 'p1', tabs: { a: { facets: ['brand'] } } };
    const c = withDesign(start, 'a', d);
    expect(c.tabs.a).toEqual({ facets: ['brand'], pdp: d });
    expect(c.pdp).toBeUndefined();
    expect(designFor(c, 'a').enabled).toBe(true);
    expect(designFor(c, 'b').enabled).toBe(false);
  });

  it('designs a source tab, never the All tab', () => {
    const pipe = { ...defaultPageConfig(), pipeline_id: 'p1' };
    expect(designIndexId(pipe, 'all', ['all', 'a', 'b'])).toBe('a');
    expect(designIndexId(pipe, 'b', ['all', 'a', 'b'])).toBe('b');
    expect(designIndexId(pipe, '', [])).toBe('');
    expect(designIndexId({ ...defaultPageConfig(), index_id: 'i1' }, 'x', [])).toBe('i1');
  });
});

describe('field values', () => {
  it('turns values into lists, text and safe links and images', () => {
    expect(asList('a, b,,c')).toEqual(['a', 'b', 'c']);
    expect(asList([1, { x: 1 }])).toEqual(['1', '{"x":1}']);
    expect(asText(true)).toBe('Yes');
    expect(asText(['a', 'b'])).toBe('a, b');
    expect(isTrue('false')).toBe(false);
    expect(isTrue('yes')).toBe(true);
    expect(safeLink('javascript:alert(1)')).toBe('');
    expect(safeLink('https://shop.test/p/1')).toBe('https://shop.test/p/1');
    expect(images(['https://cdn.test/a.jpg', 'javascript:x', 'nope'])).toEqual(['https://cdn.test/a.jpg']);
  });
});

describe('what a cell draws', () => {
  const fields = new Map<string, PdpPlacement>([
    ['image', { name: 'image', style: 'gallery', label: '' }],
    ['images', { name: 'images', style: 'gallery', label: '' }],
    ['a', { name: 'a', style: 'spec', label: '' }],
    ['b', { name: 'b', style: 'spec', label: '' }],
    ['t', { name: 't', style: 'heading', label: '' }],
    ['none', { name: 'none', style: 'text', label: '' }],
  ]);
  const product = { image: 'https://cdn.test/1.jpg', images: ['https://cdn.test/2.jpg'], a: 'x', b: 'y', t: 'Mug', none: '' };

  it('merges neighbouring images and specs, skips empty fields', () => {
    const out = cellBlocks(['image', 'images', 't', 'a', 'b', 'none', CART_ITEM], fields, product, { cart: true, placeholders: false });
    expect(out).toEqual([
      { kind: 'gallery', ids: ['image', 'images'], urls: ['https://cdn.test/1.jpg', 'https://cdn.test/2.jpg'] },
      { kind: 'field', id: 't' },
      { kind: 'specs', ids: ['a', 'b'] },
      { kind: 'cart' },
    ]);
  });

  it('keeps empty fields, and a cart the page has turned off, as placeholders in the builder', () => {
    const out = cellBlocks(['none', CART_ITEM, 'ghost'], fields, product, { cart: false, placeholders: true });
    expect(out).toEqual([{ kind: 'missing', id: 'none' }, { kind: 'missing', id: CART_ITEM }]);
  });

  it('hides a cart the page has turned off on the store', () => {
    expect(cellBlocks([CART_ITEM], fields, product, { cart: false, placeholders: false })).toEqual([]);
  });
});

describe('drag helpers', () => {
  it('finds the item a drop lands above', () => {
    const cell = document.createElement('div');
    ['a', 'b'].forEach((id, i) => {
      const el = document.createElement('div');
      cell.appendChild(el);
      dragItem(el, { kind: 'field', id, on: true });
      el.getBoundingClientRect = () => ({ top: i * 100, height: 100 } as DOMRect);
    });
    expect(dropBefore(cell, 'field', 10, 'b')).toBe('a');
    expect(dropBefore(cell, 'field', 90, 'a')).toBe('b');
    expect(dropBefore(cell, 'field', 190, 'a')).toBe(null);
  });
  it('turns a pointer position into a share of the row', () => {
    expect(widthAt(650, 0, 1000, false)).toBe(65);
  });
});
