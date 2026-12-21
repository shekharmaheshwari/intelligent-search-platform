// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
import { writable, derived } from 'svelte/store';
import type { PageConfig, Block, ChatConfig, ISPIndex, ISPPipeline, FieldConfig } from '../types.js';
import { defaultPageConfig } from '../types.js';

export const config      = writable<PageConfig>(defaultPageConfig());
export const selectedId  = writable<string | null>(null);
export const savedPageId = writable<string>('');
export const saving      = writable(false);
/** Builder centre: the block canvas or the live preview of the real page. */
export const builderView = writable<'canvas' | 'preview'>('canvas');
export const saveError   = writable('');
export const ispIndexes  = writable<ISPIndex[]>([]);
export const ispPipelines = writable<ISPPipeline[]>([]);
/** Tabs of the chosen pipeline (canvas preview and per-tab settings); empty for an index. */
export const pipelineTabs = writable<{ key: string; label: string }[]>([]);
/** Pipeline pages: the tab whose facets and chat the properties panel edits. */
export const editingTab = writable<string>('all');
/** Facet fields of each source tab's index, loaded when that tab is edited. */
export const tabFacetOptions = writable<Record<string, string[]>>({});
export const indexFields = writable<FieldConfig[]>([]);

export const facetFields  = derived(indexFields, $f => $f.filter(f => f.facet).map(f => f.name));
export const selectedBlock = derived(
  [config, selectedId],
  ([$c, $id]) => $id ? $c.blocks.find(b => b.id === $id) ?? null : null,
);

export function reorderBlocks(blocks: Block[]) { config.update(c => ({ ...c, blocks })); }
export function toggleBlock(id: string) {
  config.update(c => ({
    ...c,
    blocks: c.blocks.map(b => b.id === id ? { ...b, visible: !b.visible } : b),
  }));
}

export function patchConfig(patch: Partial<PageConfig>) { config.update(c => ({ ...c, ...patch })); }
export function patchCard(patch: Partial<PageConfig['card']>) {
  config.update(c => ({ ...c, card: { ...c.card, ...patch } }));
}
export function patchGrid(patch: Partial<PageConfig['grid']>) {
  config.update(c => ({ ...c, grid: { ...c.grid, ...patch } }));
}
export function patchChat(patch: Partial<PageConfig['chat']>) {
  config.update(c => ({ ...c, chat: { ...c.chat, ...patch } }));
}
export function patchFeatures(patch: Partial<PageConfig['features']>) {
  config.update(c => ({ ...c, features: { ...c.features, ...patch } }));
}
export function toggleFacet(field: string) {
  config.update(c => {
    const has = c.facets.includes(field);
    return { ...c, facets: has ? c.facets.filter(f => f !== field) : [...c.facets, field] };
  });
}
/**
 * Tick or untick a facet on a source tab. A tab without its own list shows
 * every facet of its source, so the first change starts from all of `options`.
 */
export function toggleTabFacet(tab: string, field: string, options: string[]) {
  config.update(c => {
    const cur = c.tabs?.[tab]?.facets ?? options;
    const facets = cur.includes(field) ? cur.filter(f => f !== field) : [...cur, field];
    return { ...c, tabs: { ...c.tabs, [tab]: { ...c.tabs?.[tab], facets } } };
  });
}
export function patchTabChat(tab: string, patch: Partial<ChatConfig>) {
  config.update(c => ({
    ...c,
    tabs: { ...c.tabs, [tab]: { ...c.tabs?.[tab], chat: { ...c.tabs?.[tab]?.chat, ...patch } } },
  }));
}
export function patchTheme(patch: Partial<PageConfig['theme']>) {
  config.update(c => ({ ...c, theme: { ...c.theme, ...patch } }));
}
