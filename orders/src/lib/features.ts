// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Whether ISP has commerce on (GET /v1/features). Anything but a clear "on" means off. */
const BASE: string = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';

export async function commerceOn(fetcher: typeof fetch = fetch, timeoutMs = 5000): Promise<boolean> {
  try {
    const res = await fetcher(`${BASE}/v1/features`, { signal: AbortSignal.timeout(timeoutMs) });
    return res.ok && (await res.json())?.commerce === true;
  } catch {
    return false;
  }
}
