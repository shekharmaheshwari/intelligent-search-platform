// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * The same feature switches for the builder in the browser. Off while loading
 * and off if ISP can't be asked; loaded once per tab.
 */
import { writable } from 'svelte/store';
import { FEATURES_OFF, serverFeatures, type Features } from './serverFeatures.js';

const BASE = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';

export const features = writable<Features>(FEATURES_OFF);

let loading: Promise<Features> | null = null;

export function loadFeatures(fetcher: typeof fetch = fetch): Promise<Features> {
  loading ??= serverFeatures(BASE, 3000, fetcher).then(f => { features.set(f); return f; });
  return loading;
}

/** Tests only. */
export function resetFeatures(): void {
  loading = null;
  features.set(FEATURES_OFF);
}
