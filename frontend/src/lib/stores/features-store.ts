// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Optional features for the console. ISP decides (GET /v1/features); the build
 * can only hide more (PUBLIC_COMMERCE_ENABLED=false). Off while loading and off
 * if ISP can't be asked.
 */
import { writable } from 'svelte/store';
import { API_BASE } from '../http';

export interface Features { commerce: boolean }
export const FEATURES_OFF: Features = { commerce: false };

/** Build flag: "false" hides commerce whatever ISP says; unset or "true" follows ISP. */
export const buildAllowsCommerce = (flag: string | undefined) => (flag ?? '').toLowerCase() !== 'false';

export function visibleFeatures(server: Features | null, buildFlag: string | undefined): Features {
  return { commerce: !!server?.commerce && buildAllowsCommerce(buildFlag) };
}

export const featuresStore = writable<Features>(FEATURES_OFF);

let loading: Promise<Features> | null = null;

export function loadFeatures(fetcher: typeof fetch = fetch, buildFlag = import.meta.env.PUBLIC_COMMERCE_ENABLED): Promise<Features> {
  loading ??= (async () => {
    let server: Features | null = null;
    if (buildAllowsCommerce(buildFlag)) {
      try {
        const res = await fetcher(`${API_BASE}/features`);
        if (res.ok) { const b = await res.json(); server = { commerce: b?.commerce === true }; }
      } catch { /* stays off */ }
    }
    const f = visibleFeatures(server, buildFlag);
    featuresStore.set(f);
    return f;
  })();
  return loading;
}

/** Tests only. */
export function resetFeatures(): void {
  loading = null;
  featuresStore.set(FEATURES_OFF);
}
