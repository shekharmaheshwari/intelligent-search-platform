// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * State shared by the page's search boxes (header and hero) and the filter
 * drawer. Both boxes edit the same query; the suggestion list shows under the
 * one being typed in.
 */
import { writable } from 'svelte/store';

/** The query as typed (both boxes are bound to it). */
export const queryText      = writable('');
/** Which box the suggestion list belongs to. */
export const suggFrom       = writable<'hero' | 'nav'>('hero');
export const imageError     = writable('');
export const preparingImage = writable(false);
export const dragOver       = writable(false);
/** Filter drawer (below the desktop breakpoint). */
export const drawerOpen     = writable(false);

/** In a site, where a search from a page without results goes (its search page path); '' = search here. */
export const searchDestination = writable('');
