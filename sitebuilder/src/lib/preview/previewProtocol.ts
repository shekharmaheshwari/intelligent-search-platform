// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Messages between the builder and its preview iframe (same origin only). */
export const PREVIEW_MESSAGE = 'isp-preview-config';
export const PREVIEW_READY   = 'isp-preview-ready';
/** { id, tools }: outline a section, scroll to it and show its toolbar; id null clears it. */
export const PREVIEW_FOCUS   = 'isp-preview-focus';
/** { id } from the iframe: this section was clicked on the page. */
export const PREVIEW_SELECT  = 'isp-preview-select';
/** { id, change } from the iframe: a toolbar button (see pageEditController.ts). */
export const PREVIEW_ACTION  = 'isp-preview-action';
export const PREVIEW_PATH    = '/preview';
