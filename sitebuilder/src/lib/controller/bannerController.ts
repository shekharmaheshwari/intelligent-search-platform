// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Add, edit and remove banner blocks. Placement is the block order (drag on the canvas). */
import { get } from 'svelte/store';
import { config, selectedId } from '../stores/builderStore.js';
import type { Block } from '../types.js';
import { defaultBanner, MAX_BANNERS, type BannerContent } from '../banner/banner.js';

export const bannerCount = (blocks: Block[]) => blocks.filter(b => b.type === 'banner').length;

/** A new banner after `afterId` (default: the selected block, else just above the footer). Selects it. */
export function addBanner(afterId: string | null = get(selectedId)): string | null {
  const blocks = get(config).blocks;
  if (bannerCount(blocks) >= MAX_BANNERS) return null;
  const id = `banner-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
  const block: Block = { id, type: 'banner', visible: true, banner: defaultBanner() };
  let at = afterId ? blocks.findIndex(b => b.id === afterId) + 1 : 0;
  if (at <= 0) { const footer = blocks.findIndex(b => b.type === 'footer'); at = footer >= 0 ? footer : blocks.length; }
  config.update(c => ({ ...c, blocks: [...c.blocks.slice(0, at), block, ...c.blocks.slice(at)] }));
  selectedId.set(id);
  return id;
}

export function patchBanner(id: string, patch: Partial<BannerContent>): void {
  config.update(c => ({ ...c, blocks: c.blocks.map(b =>
    b.id === id && b.type === 'banner' ? { ...b, banner: { ...defaultBanner(), ...b.banner, ...patch } } : b) }));
}

export function removeBanner(id: string): void {
  config.update(c => ({ ...c, blocks: c.blocks.filter(b => !(b.id === id && b.type === 'banner')) }));
  if (get(selectedId) === id) selectedId.set(null);
}
