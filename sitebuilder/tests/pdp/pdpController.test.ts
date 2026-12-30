// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, vi } from 'vitest';
import { get } from 'svelte/store';
import type { PdpDesign } from '../../src/lib/pdp/pdpTypes';

const design: PdpDesign = {
  enabled: true, breadcrumb: false, sticky_cart: false,
  fields: [{ name: 'title', style: 'heading', label: '' }],
  rows: [{ cells: [{ width: 100, boxes: [{ items: ['title', '@cart'], boxed: false }] }] }],
};
const stores = vi.hoisted(() => ({} as Record<string, any>));
vi.mock('../../src/lib/stores/builderStore.js', async () => {
  const { writable: w } = await import('svelte/store');
  stores.config = w({ index_id: 'i1' });
  return { config: stores.config };
});
vi.mock('../../src/lib/pdp/pdpStore.js', async () => {
  const { writable: w } = await import('svelte/store');
  stores.design = w(null);
  stores.source = w({});
  return { pdpIndexId: w('i1'), pdpDesign: stores.design, pdpSource: stores.source, previewDocId: w(''), pdpLookTarget: w(null) };
});

import { applyPdpEdit, syncFields } from '../../src/lib/pdp/pdpController';
import { designFor } from '../../src/lib/pdp/pdpDesign';

describe('applying preview edits', () => {
  it('a remove from the preview takes the item off the page', () => {
    stores.design.set(design);
    applyPdpEdit('i1', { kind: 'remove', id: '@cart' });
    expect(designFor(get(stores.config), 'i1').rows[0].cells[0].boxes[0].items).toEqual(['title']);
  });

  it('ignores edits for another index', () => {
    stores.config.set({ index_id: 'i1' });
    stores.design.set(design);
    applyPdpEdit('other', { kind: 'remove', id: '@cart' });
    expect(get(stores.config)).toEqual({ index_id: 'i1' });
  });
});

describe('lining fields up with ISP', () => {
  it('drops the style of a field ISP stopped returning, so the page can still be saved', () => {
    const styled: PdpDesign = {
      ...design, fields: [{ name: 'title', style: 'heading', label: '' }, { name: 'gone', style: 'text', label: '' }],
      rows: [{ cells: [{ width: 100, boxes: [{ items: ['title', 'gone'], boxed: false }] }] }],
      looks: { gone: { pad: 8 }, title: { font_size: 30 } },
    };
    stores.config.set({ index_id: 'i1', pdp: styled });
    stores.design.set(styled);
    stores.source.set({ enabled: true, indexId: 'i1', fields: [{ name: 'title', label: 'Title', type: 'text' }] });
    syncFields();
    const saved = get(stores.config).pdp;
    expect(saved.looks).toEqual({ title: { font_size: 30 } });
    expect(saved.fields.map((f: { name: string }) => f.name)).toEqual(['title']);
  });
});
