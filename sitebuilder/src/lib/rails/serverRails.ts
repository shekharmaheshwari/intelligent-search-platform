// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Rails for a page being rendered by Astro, with failures logged by page and section. */
import { withDefaults, type PageConfig } from '../types.js';
import { findRails, loadRails, type Rails } from './loadRails.js';
import type { SitePagePublic } from '../sites/types.js';

export async function railsForPage(api: string, cfg: PageConfig, pageId: string, site?: SitePagePublic | null): Promise<Rails> {
  const full = withDefaults(cfg);
  if (!full.layout || !findRails(full.layout.sections).length) return {};
  // A stand-alone search page's rails default to the page's own source.
  const own = full.index_id ? { index_id: full.index_id } : full.pipeline_id ? { pipeline_id: full.pipeline_id } : null;
  return loadRails({
    api,
    sections: full.layout.sections,
    defaultSource: site?.site.config.default_source ?? own,
    searchPath: site?.search_path ?? '',
    searchSource: site?.search_source ?? {},
    card: full.card,
    onError: (id, reason) => console.warn(`[rails] page ${pageId} section ${id}: ${reason}`),
  });
}

/** ISP as the browser reaches it (the builder preview loads rails in the browser). */
export const BROWSER_API: string = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';
