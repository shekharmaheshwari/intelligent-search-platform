// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, beforeEach } from 'vitest';
import { get } from 'svelte/store';
import { render } from '@testing-library/svelte';
import { config, selectedId } from '../../src/lib/stores/builderStore';
import { defaultPageConfig } from '../../src/lib/types';
import { addBanner, patchBanner, removeBanner } from '../../src/lib/controller/bannerController';
import { defaultBanner, MAX_BANNERS, safeLink } from '../../src/lib/banner/banner';
import PageBanner from '../../src/components/renderer/PageBanner.svelte';

const types = () => get(config).blocks.map(b => b.type);

describe('banner blocks', () => {
  beforeEach(() => { config.set(defaultPageConfig()); selectedId.set(null); });

  it('goes above the footer by default, or below the selected block, and is selected', () => {
    const a = addBanner(null);
    expect(types()).toEqual(['nav', 'search', 'grid', 'banner', 'footer']);
    expect(get(selectedId)).toBe(a);
    selectedId.set('nav');
    addBanner();
    expect(types()).toEqual(['nav', 'banner', 'search', 'grid', 'banner', 'footer']);
  });

  it('is edited and removed by id, and limited per page', () => {
    const id = addBanner(null)!;
    patchBanner(id, { title: 'Club 727', layout: 'image-left' });
    expect(get(config).blocks.find(b => b.id === id)?.banner).toMatchObject({ title: 'Club 727', layout: 'image-left', style: 'light' });
    removeBanner(id);
    expect(types()).not.toContain('banner');
    expect(get(selectedId)).toBeNull();
    for (let i = 0; i < MAX_BANNERS; i++) expect(addBanner(null)).not.toBeNull();
    expect(addBanner(null)).toBeNull();
  });

  it('only allows safe links', () => {
    for (const ok of ['/club', 'https://x.test/a', '#events', 'mailto:hi@x.test']) expect(safeLink(ok)).toBe(ok);
    for (const bad of ['javascript:alert(1)', 'data:text/html,x', ' ', 'ftp://x']) expect(safeLink(bad)).toBe('');
  });

  it('renders image, text and button; an unsafe link or image is left out', async () => {
    const { container, rerender } = render(PageBanner, { props: { banner: { ...defaultBanner(),
      title: 'Club 727', text: 'Join', image: 'https://x.test/p.jpg', image_alt: 'Plants', button_label: 'Join', button_url: '/club' } } });
    expect(container.querySelector('.isp-banner__title')?.textContent).toBe('Club 727');
    expect(container.querySelector('img')?.getAttribute('alt')).toBe('Plants');
    expect(container.querySelector('a')?.getAttribute('href')).toBe('/club');
    await rerender({ banner: { ...defaultBanner(), image: 'javascript:x', button_label: 'Go', button_url: 'javascript:x' } });
    expect(container.querySelector('img')).toBeNull();
    expect(container.querySelector('a')).toBeNull();
    expect(container.querySelector('.isp-banner')?.classList.contains('text-only')).toBe(true);
  });
});
