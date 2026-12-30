// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** The page's custom CSS in the builder (see cssEditor.ts). */
import { get } from 'svelte/store';
import { config, patchConfig, savedPageId } from '../stores/builderStore.js';
import { cssEditor } from './cssEditor.js';

export type { CssStatus } from './cssEditor.js';

const editor = cssEditor(() => get(config).custom_css, css => patchConfig({ custom_css: css }));

export const pageCss     = editor;
export const cssStatus   = editor.status;
export const cssProblems = editor.problems;
export const editCustomCss = editor.edit;
export const compileNow = editor.compileNow;

// Another page opened: nothing compiled for the previous one may land on it. (A new
// draft getting its id on first save is the same page, so that doesn't count.)
let shownId = '';
savedPageId.subscribe(id => {
  const saved = shownId === '' && id !== '';
  shownId = id;
  if (!saved) editor.reset();
});
