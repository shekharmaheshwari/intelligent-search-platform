// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Sites console (docs/style.md §6.3): a draft site edited from existing pages —
 * copy a page's look, take its header/footer/announcement as shared sections,
 * choose the home and search pages and the default source — then save. ISP
 * re-checks every page in the site and names any it would break.
 */
import { get, writable } from 'svelte/store';
import type { PageRecord } from '../types.js';
import { defaultTheme, withDefaults } from '../types.js';
import { layoutFromLegacy } from '../layout/legacy.js';
import type { SiteConfig, SiteRecord } from '../sites/types.js';
import { createSite, deleteSite, listSites, updateSite } from '../repository/sitesRepository.js';
import { fetchPages } from '../repository/pagesRepository.js';

export const siteList   = writable<SiteRecord[]>([]);
export const allPages   = writable<PageRecord[]>([]);
export const siteDraft  = writable<SiteConfig | null>(null);
export const editingId  = writable<string>('');
export const siteErrors = writable<string[]>([]);
export const siteSaved  = writable(false);

const SHARED_TYPES = ['announcement', 'header', 'footer'];

export function blankSite(): SiteConfig {
  return { name: '', slug: '', accent_color: '#6366f1', theme: defaultTheme(), custom_css: null, theme_css: null,
           shared: [], home_page_id: '', search_page_id: '', default_source: null };
}

export async function loadConsole(): Promise<void> {
  const [s, p] = await Promise.all([listSites().catch(() => []), fetchPages().catch(() => [])]);
  siteList.set(s);
  allPages.set(p);
}

export function newSite(): void { editingId.set(''); siteDraft.set(blankSite()); siteErrors.set([]); siteSaved.set(false); }

export function editSite(rec: SiteRecord): void {
  editingId.set(rec.id);
  siteDraft.set(structuredClone(rec.config));
  siteErrors.set([]);
  siteSaved.set(false);
}

export function patchSite(patch: Partial<SiteConfig>): void {
  siteSaved.set(false);
  siteDraft.update(d => (d ? { ...d, ...patch } : d));
}

/** The pages in the site being edited. */
export function pagesInSite(pages: PageRecord[], siteId: string): PageRecord[] {
  return siteId ? pages.filter(p => p.config.site_id === siteId) : [];
}

export function copyLookFrom(page: PageRecord): void {
  const cfg = withDefaults(page.config);
  patchSite({ theme: { ...cfg.theme }, accent_color: cfg.accent_color, theme_css: cfg.theme_css ?? null });
}

/** The page's header, footer and announcement become the site's shared sections. */
export function takeSharedFrom(page: PageRecord): void {
  const cfg = withDefaults(page.config);
  const layout = cfg.layout ?? layoutFromLegacy(cfg);
  patchSite({ shared: layout.sections.filter(s => SHARED_TYPES.includes(s.type)).map(s => ({ ...s, placeholder: false })) });
}

export async function saveSite(): Promise<SiteRecord | null> {
  const draft = get(siteDraft);
  if (!draft) return null;
  siteErrors.set([]);
  try {
    const id = get(editingId);
    const rec = id ? await updateSite(id, draft) : await createSite(draft);
    editingId.set(rec.id);
    siteDraft.set(structuredClone(rec.config));
    siteList.update(l => [rec, ...l.filter(s => s.id !== rec.id)]);
    siteSaved.set(true);
    return rec;
  } catch (e) {
    siteErrors.set((e as { problems?: string[] }).problems ?? [e instanceof Error ? e.message : String(e)]);
    return null;
  }
}

export async function removeSite(id: string): Promise<void> {
  await deleteSite(id);
  siteList.update(l => l.filter(s => s.id !== id));
  if (get(editingId) === id) { siteDraft.set(null); editingId.set(''); }
}
