// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * ISP login for the Orders app. ISP keeps its JWT in localStorage
 * (`isp-auth-token`), which is per-origin, so the console hands it over in the
 * link's fragment — `#isp_token=<jwt>` — which is never sent to a server. We
 * store it under the same key and strip it from the address bar.
 */
import { writable } from 'svelte/store';

const STORAGE_KEY = 'isp-auth-token';

/** ISP admin UI — where to send people to sign in again. */
export const ISP_UI_URL: string = import.meta.env.PUBLIC_ISP_UI_URL ?? 'http://localhost:3001';

/** True after ISP rejected our token (missing or expired); the page shows a sign-in notice. */
export const authRequired = writable(false);

function store(): Storage | null {
  try { return typeof localStorage !== 'undefined' ? localStorage : null; } catch { return null; }
}

function expiry(token: string): number | null {
  try {
    const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')));
    return typeof payload.exp === 'number' ? payload.exp : null;
  } catch { return null; }
}

/** Move a handed-over `#isp_token=` into storage and clean the URL. */
export function captureTokenFromUrl(): boolean {
  if (typeof window === 'undefined') return false;
  const params = new URLSearchParams(window.location.hash.slice(1));
  const token = params.get('isp_token');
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
  if (!token) return '';
  const exp = expiry(token);
  if (exp == null || exp * 1000 > Date.now()) return token;
  store()?.removeItem(STORAGE_KEY);
  return '';
}

export function authHeaders(): Record<string, string> {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/** Call on a 401 from ISP. */
export function markUnauthorized(): void {
  store()?.removeItem(STORAGE_KEY);
  authRequired.set(true);
}
