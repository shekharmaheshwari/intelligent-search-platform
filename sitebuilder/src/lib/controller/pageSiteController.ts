// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * A page's kind and site in the builder (docs/style.md §6). Joining a site takes
 * the site's shared sections: the page gets its own layout without them (the
 * backend rejects a page that duplicates one). A content page has no source.
 */
import { get, writable } from 'svelte/store';
import { config, patchConfig } from '../stores/builderStore.js';
import { layoutFromLegacy } from '../layout/legacy.js';
import { withDefaults, type PageConfig } from '../types.js';
import type { Section } from '../layout/schema.js';
import type { SiteRecord } from '../sites/types.js';
import { listSites } from '../repository/sitesRepository.js';

export const sites = writable<SiteRecord[]>([]);

export async function loadSites(): Promise<void> {
  try { sites.set(await listSites()); } catch { sites.set([]); }
}

const STARTER_CONTENT: Section[] = [
  { id: 'hero', role: 'hero', type: 'hero', region: 'lead', visible: true, content: { title: 'New page' },
    style: { variant: 'centered', settings: { background: 'plain', search: false } } },
];

/** The page's layout without the section types `site` shares (header, footer…). */
export function withoutShared(cfg: PageConfig, site: SiteRecord | undefined): PageConfig['layout'] {
  const layout = cfg.layout ?? (cfg.kind === 'content' ? { aside: 'hidden' as const, sections: STARTER_CONTENT } : layoutFromLegacy(withDefaults(cfg)));
  const shared = new Set((site?.config.shared ?? []).map(s => s.type));
  return { ...layout, sections: layout.sections.filter(s => !shared.has(s.type)) };
}

export function setPageSite(siteId: string): void {
  const cfg = get(config);
  const site = get(sites).find(s => s.id === siteId);
  patchConfig({ site_id: siteId, hidden_shared: [], layout: siteId ? withoutShared(cfg, site) : cfg.layout });
}

export function setPageKind(kind: 'search' | 'content'): void {
  const cfg = get(config);
  if (kind === 'content') {
    // No source and no results; the layout keeps everything else.
    const base = cfg.layout ?? { aside: 'hidden' as const, sections: STARTER_CONTENT };
    const sections = base.sections.filter(s => s.type !== 'results' && s.type !== 'filters');
    patchConfig({ kind, index_id: '', pipeline_id: '', tabs: {},
                  layout: { ...base, sections: sections.length ? sections : STARTER_CONTENT } });
  } else {
    // Back to the automatic search layout (pick a source above); a page in a site keeps its own, minus shared types.
    const site = get(sites).find(x => x.id === cfg.site_id);
    patchConfig({ kind, layout: cfg.site_id ? withoutShared({ ...cfg, kind, layout: null }, site) : null });
  }
}

export function toggleHiddenShared(role: string, hide: boolean): void {
  const hidden = new Set(get(config).hidden_shared ?? []);
  hide ? hidden.add(role) : hidden.delete(role);
  patchConfig({ hidden_shared: [...hidden] });
}
