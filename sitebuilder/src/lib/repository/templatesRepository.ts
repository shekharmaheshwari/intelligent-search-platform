// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** `/v1/site-templates` — saved page templates (admin). */
import { authHeaders, markUnauthorized } from '../auth.js';
import type { TemplatePackage, TemplateRecord } from '../templates/templatePackage.js';

const BASE = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';

/** A template ISP refused, with its reasons. */
export class TemplateProblemsError extends Error {
  constructor(public problems: string[]) { super(problems.join('; ')); }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${BASE}/v1/site-templates${path}`, {
    method,
    headers: { ...(body ? { 'Content-Type': 'application/json' } : {}), ...authHeaders() },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.ok) return (res.status === 204 ? undefined : await res.json()) as T;
  if (res.status === 401) markUnauthorized();
  let detail: any = null;
  try { detail = (await res.json()).detail; } catch { /* not JSON */ }
  if (Array.isArray(detail?.problems)) throw new TemplateProblemsError(detail.problems);
  throw new Error(typeof detail === 'string' ? detail : `Templates ${method} → HTTP ${res.status}`);
}

export const listTemplates  = () => call<TemplateRecord[]>('GET', '');
export const getTemplate    = (id: string) => call<TemplateRecord>('GET', `/${encodeURIComponent(id)}`);
export const createTemplate = (pkg: TemplatePackage) => call<TemplateRecord>('POST', '', pkg);
export const updateTemplate = (id: string, pkg: TemplatePackage) => call<TemplateRecord>('PUT', `/${encodeURIComponent(id)}`, pkg);
export const deleteTemplate = (id: string) => call<void>('DELETE', `/${encodeURIComponent(id)}`);
