// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Saved templates: list, save a page as one, copy a built-in one to edit, delete,
 * and say which template a page came from.
 */
import { get, writable } from 'svelte/store';
import { config } from '../stores/builderStore.js';
import { layoutFromLegacy } from '../layout/legacy.js';
import { withDefaults, type PageConfig } from '../types.js';
import type { Section } from '../layout/schema.js';
import { PAGE_TEMPLATES } from '../templates/pageTemplates.js';
import { editTemplateUrl, parseRef, type TemplatePackage, type TemplateRecord } from '../templates/templatePackage.js';
import { lookOf } from '../templates/templateLook.js';
import { createTemplate, deleteTemplate, listTemplates, TemplateProblemsError } from '../repository/templatesRepository.js';

export const savedTemplates  = writable<TemplateRecord[]>([]);
export const libraryErrors   = writable<string[]>([]);

function fail(e: unknown): null {
  libraryErrors.set(e instanceof TemplateProblemsError ? e.problems : [e instanceof Error ? e.message : String(e)]);
  return null;
}

export async function loadTemplates(): Promise<void> {
  try { savedTemplates.set(await listTemplates()); } catch { savedTemplates.set([]); }
}

async function create(pkg: TemplatePackage): Promise<TemplateRecord | null> {
  libraryErrors.set([]);
  try {
    const rec = await createTemplate(pkg);
    savedTemplates.update(l => [rec, ...l]);
    return rec;
  } catch (e) { return fail(e); }
}

/** The draft page's sections and look as a new template. Its text is kept as sample text. */
export function saveCurrentAsTemplate(name: string, description = ''): Promise<TemplateRecord | null> {
  const cfg = withDefaults(get(config));
  const layout = cfg.layout ?? layoutFromLegacy(cfg);
  return create({ name: name.trim(), description, kind: cfg.kind ?? 'search', layout: structuredClone(layout), look: lookOf(cfg) });
}

/** A built-in template as a saved one, to edit. */
export function copyBuiltin(id: string): Promise<TemplateRecord | null> {
  const t = PAGE_TEMPLATES.find(x => x.id === id);
  if (!t) return Promise.resolve(null);
  const sections: Section[] = structuredClone(t.build());
  for (const s of sections) for (const col of s.children ?? []) for (const c of col) delete c.region;
  return create({ name: `${t.label} (copy)`, description: t.description, kind: 'content', layout: { aside: 'hidden', sections } });
}

/** A blank template of a kind, to build in the editor. */
export function newTemplate(name: string): Promise<TemplateRecord | null> {
  return create({ name, kind: 'content', layout: { aside: 'hidden', sections: [
    { id: 'hero', role: 'hero', type: 'hero', region: 'lead', visible: true, content: { title: 'Page title' },
      style: { variant: 'centered', settings: { search: false } } }] } });
}

export async function removeTemplate(id: string): Promise<void> {
  try { await deleteTemplate(id); savedTemplates.update(l => l.filter(t => t.id !== id)); } catch (e) { fail(e); }
}

export interface TemplateInfo { name: string; builtin: boolean; editUrl: string; missing: boolean }

/** The template a page was started from, if it says. */
export function templateOf(cfg: Pick<PageConfig, 'template_id'>, saved: TemplateRecord[]): TemplateInfo | null {
  const ref = parseRef(cfg.template_id);
  if (!ref) return null;
  if (ref.kind === 'builtin') {
    const t = PAGE_TEMPLATES.find(x => x.id === ref.id);
    return t ? { name: t.label, builtin: true, editUrl: '/templates', missing: false } : null;
  }
  const t = saved.find(x => x.id === ref.id);
  return { name: t?.name ?? 'a deleted template', builtin: false, editUrl: editTemplateUrl(ref.id), missing: !t };
}
