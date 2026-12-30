// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * The product page's own custom CSS in the builder: on the design being edited
 * (so, on a pipeline page, per source tab). Shown only on product pages, after
 * the page's CSS. Compiled and checked by ISP like the page's (see cssEditor.ts).
 */
import { get } from 'svelte/store';
import { savedPageId } from '../stores/builderStore.js';
import { cssEditor } from '../controller/cssEditor.js';
import { patchDesign } from './pdpController.js';
import { pdpDesign, pdpIndexId } from './pdpStore.js';

export const pdpCss = cssEditor(() => get(pdpDesign).custom_css, css => patchDesign({ custom_css: css }));

// Another page, or another tab's design: problems shown belong to the old one.
savedPageId.subscribe(() => pdpCss.reset());
pdpIndexId.subscribe(() => pdpCss.reset());
