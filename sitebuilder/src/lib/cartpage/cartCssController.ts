// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** The cart page's own custom CSS in the builder. Compiled and checked by ISP like the page's (see cssEditor.ts). */
import { get } from 'svelte/store';
import { savedPageId } from '../stores/builderStore.js';
import { cssEditor } from '../controller/cssEditor.js';
import { patchCartDesign } from './cartController.js';
import { cartPageDesign } from './cartPageStore.js';

export const cartCss = cssEditor(() => get(cartPageDesign).custom_css, css => patchCartDesign({ custom_css: css }));

savedPageId.subscribe(() => cartCss.reset());
