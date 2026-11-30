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
