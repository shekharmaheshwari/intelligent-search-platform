// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Set inside the builder's preview: searches there are the page creator's, not a
 * shopper's, so they are not recorded in analytics or the shopper's view history.
 */
let preview = false;

export function setPreviewMode(on: boolean): void { preview = on; }
export function isPreviewMode(): boolean { return preview; }
