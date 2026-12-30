// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
/** Keep the submitted search in `?q=` so result pages can be shared and reloaded. */

export function readQueryFromUrl(): string {
  if (typeof window === 'undefined') return '';
  return new URLSearchParams(window.location.search).get('q') ?? '';
}

/** Update `?q=` without reloading or adding a history entry; other params are kept. */
export function pushQueryToUrl(q: string): void {
  if (typeof window === 'undefined') return;
  const url = new URL(window.location.href);
  if (q) url.searchParams.set('q', q);
  else   url.searchParams.delete('q');
  if (url.href !== window.location.href) history.replaceState(history.state, '', url);
}

/** Pipeline pages keep the open tab in `?tab=`, so back from a product page lands on it. */
export function readTabFromUrl(): string {
  if (typeof window === 'undefined') return '';
  return new URLSearchParams(window.location.search).get('tab') ?? '';
}

export function pushTabToUrl(tab: string | null): void {
  if (typeof window === 'undefined') return;
  const url = new URL(window.location.href);
  if (tab) url.searchParams.set('tab', tab);
  else     url.searchParams.delete('tab');
  if (url.href !== window.location.href) history.replaceState(history.state, '', url);
}
