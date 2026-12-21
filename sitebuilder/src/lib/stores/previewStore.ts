// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { writable } from 'svelte/store';

/** True inside the builder preview: sample (placeholder) sections are drawn there only. */
export const previewMode = writable(false);
