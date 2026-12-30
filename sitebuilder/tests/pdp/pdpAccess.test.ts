// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { servesProducts } from '../../src/lib/pdp/pdpAccess';
import { defaultPageConfig, type PageConfig } from '../../src/lib/types';

const on = { enabled: true, fields: [{ name: 'title', style: 'heading' as const, label: '' }], rows: [], breadcrumb: false, sticky_cart: false, header: true, footer: true };

describe('which products a published page serves', () => {
  it('an index page: only its own index, with the design on', () => {
    const page: PageConfig = { ...defaultPageConfig(), index_id: 'i1', pdp: on };
    expect(servesProducts(page, 'i1')).toBe(true);
    expect(servesProducts(page, 'other')).toBe(false);
    expect(servesProducts({ ...page, pdp: { ...on, enabled: false } }, 'i1')).toBe(false);
  });

  it('a pipeline page: only sources it has now, never a removed or turned-off one', () => {
    const page: PageConfig = { ...defaultPageConfig(), pipeline_id: 'p1', tabs: { tech: { pdp: on }, gone: { pdp: on } } };
    expect(servesProducts(page, 'tech', ['all', 'tech'])).toBe(true);
    expect(servesProducts(page, 'gone', ['all', 'tech'])).toBe(false);
    expect(servesProducts(page, 'all', ['all', 'tech'])).toBe(false);
    expect(servesProducts(page, 'tech', [])).toBe(false);
  });
});
