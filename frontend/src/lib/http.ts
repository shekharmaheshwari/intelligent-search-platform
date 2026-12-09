// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

/**
 * Shared fetch wrapper for repositories: JSON headers, the admin JWT when auth
 * is on, and a typed ``ApiError`` (status + parsed body) on non-2xx responses,
 * so callers can show the backend's own validation messages.
 *
 * Behaves like ``req`` in ``api.ts``; new code should use this one.
 */
export const API_BASE: string = import.meta.env.PUBLIC_API_URL || 'http://localhost:8001/v1';
const AUTH_ENABLED = import.meta.env.PUBLIC_AUTH_ENABLED === 'true';
const API_ROOT = API_BASE.replace('/v1', '');

export class ApiError extends Error {
  constructor(readonly status: number, readonly body: unknown, text: string) {
    super(`${status} ${text}`);
    this.name = 'ApiError';
  }

  /** FastAPI puts messages in ``detail``: a string, or ``{errors: [...]}`` for our 422s. */
  get messages(): string[] {
    const detail = (this.body as { detail?: unknown } | null)?.detail;
    if (typeof detail === 'string') return [detail];
    const errors = (detail as { errors?: unknown } | null)?.errors;
    if (Array.isArray(errors)) return errors.map(String);
    if (Array.isArray(detail)) {   // pydantic shape errors
      return detail.map(d => `${(d.loc ?? []).slice(1).join('.')}: ${d.msg}`);
    }
    return [this.message];
  }
}

export async function req<T>(path: string, opts: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(opts.headers as Record<string, string>),
  };
  if (AUTH_ENABLED) {
    const token = typeof localStorage !== 'undefined' ? localStorage.getItem('isp-auth-token') : null;
    if (token) headers['Authorization'] = `Bearer ${token}`;
  }
  const res = await fetch(`${API_BASE}${path}`, { ...opts, headers });
  if (res.status === 401 && AUTH_ENABLED) {
    localStorage.removeItem('isp-auth-token');
    window.location.href = `${API_ROOT}/auth/login`;
    throw new Error('Session expired — redirecting to login');
  }
  if (!res.ok) {
    const text = await res.text();
    let body: unknown = null;
    try { body = JSON.parse(text); } catch { /* not JSON */ }
    throw new ApiError(res.status, body, text);
  }
  if (res.status === 204 || res.headers.get('content-length') === '0') return undefined as T;
  return res.json() as Promise<T>;
}
