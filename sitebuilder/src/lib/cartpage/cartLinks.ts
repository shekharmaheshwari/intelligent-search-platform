// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Links to a page's cart page and back from it. */
import { backTrail, type Crumb } from '../pdp/pdpLinks.js';

const enc = encodeURIComponent;

/** The cart page of a published page ('' without a page). */
export const cartHref = (pageId: string) => (pageId ? `/p/${enc(pageId)}/cart` : '');

/** "Back" and the breadcrumb for the cart page: back to the search the shopper left. */
export function cartTrail(pageId: string, store: string): { back: string; crumbs: Crumb[] } {
  const t = backTrail(pageId, store, { pipeline: false, indexId: '' });
  return { back: t.back, crumbs: [t.crumbs[0], { label: 'Cart', href: cartHref(pageId) }] };
}

/** The cart page for the published page a path is on (/p/<id>, /p/<id>/product…), or ''. */
export function cartHrefFromPath(path: string): string {
  const m = /^\/p\/([^/?#]+)(?:\/|$)/.exec(path);
  return m ? `/p/${m[1]}/cart` : '';
}
