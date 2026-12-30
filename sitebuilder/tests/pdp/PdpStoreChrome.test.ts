// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/svelte';
import PdpStoreHeader from '../../src/components/renderer/pdp/PdpStoreHeader.svelte';
import PdpStorefront from '../../src/components/renderer/pdp/PdpStorefront.svelte';
import StoreFooter from '../../src/components/renderer/StoreFooter.svelte';
import { defaultPageConfig, type PageConfig } from '../../src/lib/types';

const page = (over: Partial<PageConfig> = {}): PageConfig => {
  const c = defaultPageConfig();
  return {
    ...c, index_id: 'i1', page_title: 'Grounded Gardens', logo_text: 'GG Shop', footer_text: 'Plants, delivered',
    theme: { ...c.theme, nav_search: true, announcement: 'Free shipping' },
    nav_links: [{ label: 'Shop', url: '/shop' }],
    pdp: { enabled: true, fields: [{ name: 'title', style: 'heading', label: '' }], rows: [], breadcrumb: true, sticky_cart: false, header: true, footer: true },
    ...over,
  };
};

describe('product page header and footer', () => {
  it('uses the search page header: announcement, brand, links, and a search that goes to the search page', () => {
    const { container } = render(PdpStoreHeader, { config: page(), homeHref: '/p/pg?tab=t1' });
    expect(screen.getByRole('note').textContent).toBe('Free shipping');
    expect(screen.getByRole('link', { name: 'GG Shop' }).getAttribute('href')).toBe('/p/pg?tab=t1');
    expect(screen.getByRole('link', { name: 'Shop' }).getAttribute('href')).toBe('/shop');
    expect(container.querySelector('form[role="search"]')!.getAttribute('action')).toBe('/p/pg');
  });

  it('goes nowhere in the builder preview', () => {
    render(PdpStoreHeader, { config: page(), homeHref: '#', inert: true });
    expect(screen.getByRole('link', { name: 'GG Shop' }).getAttribute('href')).toBe('#');
    expect(screen.queryByRole('link', { name: 'Shop' })).toBeNull();
  });

  it('shows the footer text, or © year and the store', () => {
    render(StoreFooter, { config: page() });
    expect(screen.getByText('Plants, delivered')).toBeTruthy();
    const { container } = render(StoreFooter, { config: page({ footer_text: '' }) });
    expect(container.textContent).toContain(`© ${new Date().getFullYear()} Grounded Gardens`);
  });

  it('the storefront draws them unless the design turns them off', () => {
    const props = { pageId: 'pg', indexId: 'i1', product: { id: 'd1', title: 'Hoya' } };
    const on = render(PdpStorefront, { ...props, config: page() });
    expect(on.container.querySelector('.isp-nav')).toBeTruthy();
    expect(on.container.querySelector('.isp-footer')).toBeTruthy();
    on.unmount();
    const off = render(PdpStorefront, { ...props, config: page({ pdp: { ...page().pdp!, header: false, footer: false } }) });
    expect(off.container.querySelector('.isp-nav')).toBeNull();
    expect(off.container.querySelector('.isp-footer')).toBeNull();
  });
});
