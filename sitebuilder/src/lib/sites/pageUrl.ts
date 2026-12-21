// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Where shoppers see a page: inside its site (with the site's look, header and
 * footer) when it belongs to one, otherwise its stand-alone address.
 */
import type { PageRecord } from '../types.js';
import type { SiteRecord } from './types.js';

export function pageUrl(page: PageRecord, sites: SiteRecord[]): string {
  const site = page.config.site_id ? sites.find(s => s.id === page.config.site_id) : undefined;
  if (!site) return page.url;
  const base = site.url || `/s/${site.slug}`;
  return site.config.home_page_id === page.id ? base : `${base}/${page.config.slug || page.id}`;
}
