// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Product rail results for the page being shown, by section id (lib/rails/loadRails.ts). */
import { writable } from 'svelte/store';
import type { Rails } from '../rails/loadRails.js';

export const rails = writable<Rails>({});
