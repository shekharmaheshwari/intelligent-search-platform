// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Messages between the builder and its preview iframe (/preview), same origin only.
 * builder → preview: the page config as edited (unsaved), and the selected section.
 * preview → builder: ready, a section the user clicked, and product and cart page drags.
 */
import type { PageConfig } from '../types.js';
import type { PdpEdit } from '../pdp/pdpTypes.js';
import type { LayoutEdit } from '../layout/layoutTypes.js';

/** The product page preview: which product to draw ('null' = the search page). */
export type ProductTarget = { indexId: string; docId: string } | null;

export type ToPreview =
  | { type: 'isp-preview:config'; config: PageConfig }
  | { type: 'isp-preview:selected'; id: string | null }
  | { type: 'isp-preview:product'; target: ProductTarget }
  /** Draw the cart page (with a sample cart) instead of the search page. */
  | { type: 'isp-preview:cart'; on: boolean };

export type FromPreview =
  | { type: 'isp-preview:ready' }
  | { type: 'isp-preview:select'; id: string }
  | { type: 'isp-preview:pdp-edit'; indexId: string; edit: PdpEdit }
  | { type: 'isp-preview:cart-edit'; edit: LayoutEdit };

/** The message, if it is one of ours from this origin; otherwise null. */
export function readMessage<T extends ToPreview | FromPreview>(e: MessageEvent, from: Window | null | undefined): T | null {
  if (e.origin !== window.location.origin || !from || e.source !== from) return null;
  const d = e.data;
  return d && typeof d === 'object' && typeof d.type === 'string' && d.type.startsWith('isp-preview:') ? (d as T) : null;
}

export function send(to: Window | null | undefined, msg: ToPreview | FromPreview): void {
  to?.postMessage(msg, window.location.origin);
}

/**
 * Settings the search on the page is set up from when it starts (source, facets,
 * tabs, page size). When one changes, the preview restarts the page instead of
 * only re-rendering it.
 */
export function searchKey(c: PageConfig): string {
  return JSON.stringify([c.index_id, c.pipeline_id, c.facets, c.tabs ?? null, c.grid?.per_page, c.card, c.features, c.chat]);
}
