// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * What the builder's centre shows. The block canvas only knows the automatic
 * search layout, so a page with its own sections opens in the live preview, and
 * a content page (no blocks at all) always shows it. Search pages keep a way
 * back to the blocks: that is where cards, facets and chat are set.
 */
import { derived } from 'svelte/store';
import { builderView, config, selectedId } from '../stores/builderStore.js';
import { selectedSection } from '../stores/sectionFocusStore.js';
import type { PageConfig } from '../types.js';

/** The page is drawn from its own sections, not from the blocks. */
export const usesSections = derived(config, $c => !!$c.layout);
/** Whether the block canvas has anything to do with this page. */
export const hasBlocks    = derived(config, $c => ($c.kind ?? 'search') !== 'content');
export const activeView   = derived([builderView, hasBlocks], ([$v, $b]) => ($b ? $v : 'preview'));

/** Opening a page: start on what it really looks like. */
export function openInBestView(cfg: PageConfig): void {
  selectedId.set(null);
  selectedSection.set(null);
  builderView.set(cfg.layout ? 'preview' : 'canvas');
}
