// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Links in a page's header (Home, Shop, Contact …), left to right. */
import { safeLink } from '../banner/banner.js';

export interface NavLink { label: string; url: string }

/** Matches the backend's MAX_NAV_LINKS. */
export const MAX_NAV_LINKS = 12;
export const MAX_LABEL = 40;

/** Links fit to show: a label, and a safe URL (or none, shown as plain text). */
export function visibleLinks(links: NavLink[] | undefined): { label: string; href: string }[] {
  return (links ?? [])
    .filter(l => l?.label?.trim())
    .slice(0, MAX_NAV_LINKS)
    .map(l => ({ label: l.label.trim(), href: safeLink(l.url) }));
}

export const addLink = (links: NavLink[]): NavLink[] =>
  links.length >= MAX_NAV_LINKS ? links : [...links, { label: 'New link', url: '/' }];

export const updateLink = (links: NavLink[], i: number, patch: Partial<NavLink>): NavLink[] =>
  links.map((l, j) => (j === i ? { ...l, ...patch } : l));

export const removeLink = (links: NavLink[], i: number): NavLink[] => links.filter((_, j) => j !== i);

export function moveLink(links: NavLink[], i: number, by: -1 | 1): NavLink[] {
  const j = i + by;
  if (j < 0 || j >= links.length) return links;
  const out = [...links];
  [out[i], out[j]] = [out[j], out[i]];
  return out;
}
