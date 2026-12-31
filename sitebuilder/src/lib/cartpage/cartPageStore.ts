// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Builder state for designing the cart page. */
import { derived, writable } from 'svelte/store';
import { config } from '../stores/builderStore.js';
import { cartDesignOf } from './cartDesign.js';
import type { LookRef } from '../layout/layoutTypes.js';

/** The page's cart design (the default layout when none is saved yet). */
export const cartPageDesign = derived(config, $c => cartDesignOf($c));

/** The row, cell or component whose ⚙ was clicked in the cart preview; null = none open. */
export const cartLookTarget = writable<LookRef | null>(null);
