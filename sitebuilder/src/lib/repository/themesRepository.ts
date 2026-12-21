// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** `/v1/site-themes` — theme library and package checks (admin). */
import { authHeaders, markUnauthorized } from '../auth.js';
import type { ThemePackage } from '../themes/package.js';

const BASE = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';

export interface ThemeRecord { id: string; name: string; package: ThemePackage; created_at: string; updated_at: string }

/** A package ISP refused, with its reasons. */
export class ThemeProblemsError extends Error {
  constructor(public problems: string[]) { super(problems.join('; ')); }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${BASE}/v1/site-themes${path}`, {
    method,
    headers: { ...(body ? { 'Content-Type': 'application/json' } : {}), ...authHeaders() },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.ok) return (res.status === 204 ? undefined : await res.json()) as T;
  if (res.status === 401) markUnauthorized();
  let detail: any = null;
  try { detail = (await res.json()).detail; } catch { /* not JSON */ }
  if (Array.isArray(detail?.problems)) throw new ThemeProblemsError(detail.problems);
  throw new Error(typeof detail === 'string' ? detail : `Themes ${method} → HTTP ${res.status}`);
}

/** Checked and normalised by ISP (ids filled, CSS compiled, sample content marked). */
export const validateTheme = (pkg: unknown) => call<ThemePackage>('POST', '/validate', pkg);
export const listThemes    = () => call<ThemeRecord[]>('GET', '');
export const saveTheme     = (pkg: ThemePackage) => call<ThemeRecord>('POST', '', pkg);
export const deleteTheme   = (id: string) => call<void>('DELETE', `/${encodeURIComponent(id)}`);
