// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
/**
 * Site Builder pages, stored by ISP (`/v1/pages`). Admin routes need the ISP login;
 * published pages read `/v1/pages/{id}/public` instead (see pages/p/[id].astro).
 */
import type { PageRecord, PageConfig } from '../types.js';
import { authHeaders, markUnauthorized } from '../auth.js';
import { cssProblemsFrom } from './siteCssRepository.js';

const BASE = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';

/** Error carrying ISP's `detail` message (e.g. "Slug 'x' is already used by another page"). */
export class PagesError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function _request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: { ...(body ? { 'Content-Type': 'application/json' } : {}), ...authHeaders() },
    body:    body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    if (res.status === 401) markUnauthorized();
    let detail = '';
    try {
      const d = (await res.json()).detail;
      const problems = cssProblemsFrom(d);
      if (typeof d === 'string') detail = d;
      else if (problems) detail = `Custom CSS: ${problems.map(p => (p.line ? `line ${p.line}: ` : '') + p.message).join('; ')}`;
    } catch { /* not JSON */ }
    throw new PagesError(res.status, detail || (res.status === 401
      ? 'Your ISP sign-in is missing or has expired.'
      : `Pages ${method} ${path} → HTTP ${res.status}`));
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export async function fetchPages(indexId?: string): Promise<PageRecord[]> {
  return _request('GET', indexId ? `/v1/pages?index_id=${encodeURIComponent(indexId)}` : '/v1/pages');
}

export async function fetchPage(id: string): Promise<PageRecord> {
  return _request('GET', `/v1/pages/${encodeURIComponent(id)}`);
}

export async function createPage(config: PageConfig): Promise<PageRecord> {
  return _request('POST', '/v1/pages', { config });
}

export async function updatePage(id: string, config: PageConfig): Promise<PageRecord> {
  return _request('PUT', `/v1/pages/${encodeURIComponent(id)}`, { config });
}

export async function deletePage(id: string): Promise<void> {
  return _request('DELETE', `/v1/pages/${encodeURIComponent(id)}`);
}
