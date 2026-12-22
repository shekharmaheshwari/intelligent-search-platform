// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
// Regression: an upload finishing after the user selects another banner must not change that banner.
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { get } from 'svelte/store';
import { render, fireEvent } from '@testing-library/svelte';
import { config, savedPageId, selectedId } from '../../src/lib/stores/builderStore';
import { defaultPageConfig } from '../../src/lib/types';
import { addBanner } from '../../src/lib/controller/bannerController';
import BannerSettings from '../../src/components/builder/BannerSettings.svelte';
import { flush } from '../helpers';

const pending: { resolve: (v: string) => void; reject: (e: Error) => void }[] = [];
vi.mock('../../src/lib/banner/bannerImage', () => ({
  bannerImageToDataUrl: vi.fn(() => new Promise<string>((resolve, reject) => pending.push({ resolve, reject }))),
}));

const bannerOf = (id: string) => get(config).blocks.find(b => b.id === id)?.banner;
const file = () => new File(['x'], 'a.png', { type: 'image/png' });

async function startUpload(container: HTMLElement) {
  const input = container.querySelector('input[type=file]') as HTMLInputElement;
  Object.defineProperty(input, 'files', { value: [file()], configurable: true });
  await fireEvent.change(input);
}

describe('banner image upload', () => {
  beforeEach(() => { pending.length = 0; config.set(defaultPageConfig()); selectedId.set(null); savedPageId.set('page-1'); });

  it('applies the image to the banner it started on, even after switching banners', async () => {
    const a = addBanner(null)!, b = addBanner(null)!;
    const { container, rerender } = render(BannerSettings, { props: { id: a, banner: bannerOf(a) } });
    await startUpload(container);
    expect(container.querySelector('.upload-btn')?.textContent).toBe('Processing…');

    await rerender({ id: b, banner: bannerOf(b) });
    expect(container.querySelector('.upload-btn')?.textContent).not.toBe('Processing…');
    pending[0].resolve('data:image/webp;base64,AAAA');
    await flush();

    expect(bannerOf(a)?.image).toBe('data:image/webp;base64,AAAA');
    expect(bannerOf(b)?.image).toBe('');
  });

  it('drops the image if another page was opened meanwhile, and keeps a failed upload\'s error on its own banner', async () => {
    const a = addBanner(null)!, b = addBanner(null)!;
    const { container, rerender } = render(BannerSettings, { props: { id: a, banner: bannerOf(a) } });
    await startUpload(container);
    savedPageId.set('page-2');
    pending[0].resolve('data:image/webp;base64,AAAA');
    await flush();
    expect(bannerOf(a)?.image).toBe('');

    await startUpload(container);
    await rerender({ id: b, banner: bannerOf(b) });
    pending[1].reject(new Error('Use a PNG, JPEG, WebP or GIF image.'));
    await flush();
    expect(container.querySelector('.err')).toBeNull();
  });
});
