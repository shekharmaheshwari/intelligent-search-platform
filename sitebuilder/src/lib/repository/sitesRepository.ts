// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** `/v1/sites` — sites (admin). Published sites read the `/public` routes from pages/s/. */
import { authHeaders, markUnauthorized } from '../auth.js';
import type { SiteConfig, SiteRecord } from '../sites/types.js';

const BASE = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';

/** ISP refused the site; `problems` name the pages affected. */
export class SiteProblemsError extends Error {
  constructor(public problems: string[]) { super(problems.join('; ')); }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${BASE}/v1/sites${path}`, {
    method,
    headers: { ...(body ? { 'Content-Type': 'application/json' } : {}), ...authHeaders() },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.ok) return (res.status === 204 ? undefined : await res.json()) as T;
  if (res.status === 401) markUnauthorized();
  let detail: any = null;
  try { detail = (await res.json()).detail; } catch { /* not JSON */ }
  if (Array.isArray(detail?.problems)) throw new SiteProblemsError(detail.problems);
  if (Array.isArray(detail)) throw new SiteProblemsError(detail.map((d: any) => `${(d.loc ?? []).slice(1).join('.')}: ${d.msg}`));
  throw new Error(typeof detail === 'string' ? detail : `Sites ${method} → HTTP ${res.status}`);
}

export const listSites  = () => call<SiteRecord[]>('GET', '');
export const createSite = (cfg: SiteConfig) => call<SiteRecord>('POST', '', cfg);
export const updateSite = (id: string, cfg: SiteConfig) => call<SiteRecord>('PUT', `/${encodeURIComponent(id)}`, cfg);
export const deleteSite = (id: string) => call<void>('DELETE', `/${encodeURIComponent(id)}`);
