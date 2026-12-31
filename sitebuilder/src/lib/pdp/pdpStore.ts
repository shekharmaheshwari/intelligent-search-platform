// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Builder state for designing the product page. */
import { derived, writable } from 'svelte/store';
import type { LookRef } from './pdpTypes.js';
import { config, pipelineTabs } from '../stores/builderStore.js';
import { designFor, designIndexId } from './pdpDesign.js';
import type { PdpSource } from './pdpRepository.js';

export type PageKind = 'search' | 'product' | 'cart';

/** Which page the builder designs: the search page, the product page or the cart page. */
export const pageKind = writable<PageKind>('search');
/** Pipeline pages: the source tab whose product page is designed. */
export const pdpTab = writable<string>('');
/** The product shown in the preview ('' = ISP's sample product). */
export const previewDocId = writable<string>('');

/** The row, cell or component whose ⚙ was clicked in the preview; null = no settings open. */
export const pdpLookTarget = writable<LookRef | null>(null);

export interface PdpSourceState extends PdpSource {
  indexId: string;
  loading: boolean;
  error:   string;
}
export const pdpSource = writable<PdpSourceState>({
  indexId: '', enabled: false, fields: [], sampleId: '', loading: false, error: '',
});

/** The index whose products are being designed. */
export const pdpIndexId = derived(
  [config, pdpTab, pipelineTabs],
  ([$c, $tab, $tabs]) => designIndexId($c, $tab, $tabs.map(t => t.key)),
);

/** That index's design (defaults when none is saved yet). */
export const pdpDesign = derived([config, pdpIndexId], ([$c, $id]) => designFor($c, $id));

/** What the preview draws: a product while designing the product page, else the search page (null). */
export const productTarget = derived(
  [pageKind, pdpIndexId, previewDocId, pdpSource],
  ([$kind, $id, $doc, $src]) =>
    $kind === 'product' && $id ? { indexId: $id, docId: $doc || ($src.indexId === $id ? $src.sampleId : '') } : null,
);
