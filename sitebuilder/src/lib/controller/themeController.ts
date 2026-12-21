// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Themes in the builder: check a package with ISP, show what applying would
 * do, apply it (undoable), import/export .json files and keep a library.
 */
import { get, writable } from 'svelte/store';
import { config } from '../stores/builderStore.js';
import type { PageConfig } from '../types.js';
import { applyThemePackage, type ApplySummary } from '../themes/applyTheme.js';
import { exportThemePackage } from '../themes/exportTheme.js';
import type { ThemePackage } from '../themes/package.js';
import { deleteTheme, listThemes, saveTheme, validateTheme, type ThemeRecord } from '../repository/themesRepository.js';

export interface PendingTheme { pkg: ThemePackage; summary: ApplySummary; config: PageConfig }

export const pendingTheme = writable<PendingTheme | null>(null);
export const themeErrors  = writable<string[]>([]);
export const library      = writable<ThemeRecord[]>([]);
/** Config before the last apply, for one-step undo. */
export const undoConfig   = writable<PageConfig | null>(null);

function fail(e: unknown) {
  themeErrors.set((e as { problems?: string[] })?.problems ?? [e instanceof Error ? e.message : String(e)]);
}

/** Check the package with ISP and work out what applying it would change. */
export async function previewTheme(raw: unknown): Promise<void> {
  themeErrors.set([]);
  pendingTheme.set(null);
  try {
    const pkg = await validateTheme(raw);
    const result = applyThemePackage(get(config), pkg);
    if (!result.ok) { themeErrors.set(result.problems); return; }
    pendingTheme.set({ pkg, summary: result.summary, config: result.config });
  } catch (e) { fail(e); }
}

export function applyPending(): void {
  const p = get(pendingTheme);
  if (!p) return;
  undoConfig.set(structuredClone(get(config)));
  config.set(p.config);
  pendingTheme.set(null);
}

export function cancelPending(): void { pendingTheme.set(null); }

export function undoTheme(): void {
  const prev = get(undoConfig);
  if (prev) { config.set(prev); undoConfig.set(null); }
}

export async function importThemeFile(file: File): Promise<void> {
  if (file.size > 400_000) { themeErrors.set(['That file is larger than 400 KB']); return; }
  let raw: unknown;
  try { raw = JSON.parse(await file.text()); } catch { themeErrors.set(["That file isn't valid JSON"]); return; }
  await previewTheme(raw);
}

export function exportThemeFile(name: string): void {
  const pkg = exportThemePackage(get(config), name);
  const url = URL.createObjectURL(new Blob([JSON.stringify(pkg, null, 2)], { type: 'application/json' }));
  const a = Object.assign(document.createElement('a'), { href: url, download: `${slug(pkg.name)}.theme.json` });
  a.click();
  URL.revokeObjectURL(url);
}

const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'theme';

export async function loadLibrary(): Promise<void> {
  try { library.set(await listThemes()); } catch { library.set([]); }
}

export async function saveCurrentAsTheme(name: string): Promise<void> {
  themeErrors.set([]);
  try {
    const rec = await saveTheme(exportThemePackage(get(config), name));
    library.update(l => [rec, ...l]);
  } catch (e) { fail(e); }
}

export async function removeFromLibrary(id: string): Promise<void> {
  try { await deleteTheme(id); library.update(l => l.filter(t => t.id !== id)); } catch (e) { fail(e); }
}
