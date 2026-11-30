// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
/**
 * ISP login for the Site Builder.
 *
 * ISP keeps its JWT in localStorage (`isp-auth-token`), which is per-origin, so a
 * Site Builder on another port can't read it. ISP's sidebar link therefore hands
 * the token over in the URL fragment — `/builder#isp_token=<jwt>` — which is never
 * sent to a server; we store it under the same key and strip it from the address bar.
 * When both apps are served from one origin (nginx), the token is simply shared.
 *
 * `PUBLIC_ISP_API_KEY` remains as an optional fallback for local setups without login.
 */
import { writable } from 'svelte/store';

const STORAGE_KEY = 'isp-auth-token';
const FALLBACK    = import.meta.env.PUBLIC_ISP_API_KEY ?? '';

/** ISP admin UI — where to send people to sign in again. */
export const ISP_UI_URL = import.meta.env.PUBLIC_ISP_UI_URL ?? 'http://localhost:3001';

/** True after ISP rejected our token (missing or expired) — the builder shows a sign-in notice. */
export const authRequired = writable(false);

function store(): Storage | null {
  try { return typeof localStorage !== 'undefined' ? localStorage : null; } catch { return null; }
}

/** Seconds-since-epoch expiry from a JWT payload, or null if it can't be read. */
function expiry(token: string): number | null {
  try {
    const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')));
    return typeof payload.exp === 'number' ? payload.exp : null;
  } catch {
    return null;
  }
}

/** Move a handed-over `#isp_token=` into storage and clean the URL. */
export function captureTokenFromUrl(): boolean {
  if (typeof window === 'undefined') return false;
  const params = new URLSearchParams(window.location.hash.slice(1));
  const token  = params.get('isp_token');
  if (!token) return false;
  store()?.setItem(STORAGE_KEY, token);
  authRequired.set(false);
  params.delete('isp_token');
  const rest = params.toString();
  history.replaceState(null, '', window.location.pathname + window.location.search + (rest ? `#${rest}` : ''));
  return true;
}

export function getToken(): string {
  const token = store()?.getItem(STORAGE_KEY) ?? '';
  if (token) {
    const exp = expiry(token);
    if (exp == null || exp * 1000 > Date.now()) return token;
    store()?.removeItem(STORAGE_KEY);         // expired
  }
  return FALLBACK;
}

export function authHeaders(): Record<string, string> {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/** Call on a 401 from an admin route. */
export function markUnauthorized(): void {
  store()?.removeItem(STORAGE_KEY);
  authRequired.set(true);
}

// Pick up a handed-over token as early as possible, before any request is made.
captureTokenFromUrl();
// Same-page hand-over (only the #fragment changed, so no reload): store it and reload with the new login.
if (typeof window !== 'undefined') {
  window.addEventListener('hashchange', () => { if (captureTokenFromUrl()) window.location.reload(); });
}
