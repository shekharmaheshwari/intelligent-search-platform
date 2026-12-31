// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Which optional ISP features are on, read on the server before a published
 * page is rendered (so the first response is already right). Anything other
 * than a quick, clear "on" from ISP means off.
 */
export interface Features { commerce: boolean }

export const FEATURES_OFF: Features = { commerce: false };

export async function serverFeatures(api: string, timeoutMs = 1500, fetcher: typeof fetch = fetch): Promise<Features> {
  try {
    const res = await fetcher(`${api}/v1/features`, { signal: AbortSignal.timeout(timeoutMs) });
    if (!res.ok) return FEATURES_OFF;
    const body = await res.json();
    return { commerce: body?.commerce === true };
  } catch {
    return FEATURES_OFF;
  }
}
