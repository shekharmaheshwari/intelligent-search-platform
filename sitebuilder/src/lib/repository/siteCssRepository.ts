// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * `/v1/site-css/preview` — compile custom CSS/SCSS with the same backend pipeline
 * that runs on save (docs/style.md §4.1). Admin only.
 */
import { authHeaders, markUnauthorized } from '../auth.js';

const BASE = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';

export interface CssProblem { line: number; column: number; message: string }

/** CSS the backend rejected, with editor positions. */
export class CssProblemsError extends Error {
  constructor(public problems: CssProblem[]) { super(problems.map(p => p.message).join('; ')); }
}

/** Pull line/column problems out of a 422 `detail`, or null if it isn't one. */
export function cssProblemsFrom(detail: unknown): CssProblem[] | null {
  const d = detail as { problems?: unknown };
  return d && typeof d === 'object' && Array.isArray(d.problems) ? d.problems as CssProblem[] : null;
}

export async function previewCss(
  source: string, lang: 'css' | 'scss', owner: 'theme' | 'site' | 'page' = 'page',
): Promise<{ compiled: string; hash: string }> {
  const res = await fetch(`${BASE}/v1/site-css/preview`, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body:    JSON.stringify({ source, lang, owner }),
  });
  if (res.ok) return res.json();
  if (res.status === 401) markUnauthorized();
  let detail: unknown = null;
  try { detail = (await res.json()).detail; } catch { /* not JSON */ }
  const problems = cssProblemsFrom(detail);
  if (problems) throw new CssProblemsError(problems);
  throw new Error(typeof detail === 'string' ? detail : `CSS preview → HTTP ${res.status}`);
}
