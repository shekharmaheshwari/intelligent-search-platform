// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Editing a saved template in the builder (`/builder?template=<id>`): its sections
 * and look load into the draft like a page's, with the same panel (colours, type,
 * themes, CSS/SCSS), preview and on-page tools; saving writes the template, not a page. Pages already made from it keep
 * their own copy.
 */
import { get, writable } from 'svelte/store';
import { config, savedPageId } from '../stores/builderStore.js';
import { defaultPageConfig } from '../types.js';
import type { Section } from '../layout/schema.js';
import type { TemplateRecord } from '../templates/templatePackage.js';
import { TemplateProblemsError, updateTemplate } from '../repository/templatesRepository.js';
import { openInBestView } from './builderViewController.js';
import { lookOf, lookPatch } from '../templates/templateLook.js';

export const editingTemplate   = writable<TemplateRecord | null>(null);
/** The template's description (the name is the draft's page title). */
export const templateDescription = writable('');
export const templateSaveState = writable<{ saving: boolean; saved: boolean; problems: string[] }>({ saving: false, saved: false, problems: [] });

/** In the editor all of a template's text is simply its text; ISP marks it as sample again on save. */
function asText(sections: Section[]): Section[] {
  return sections.map(s => ({ ...s, placeholder: false, ...(s.children ? { children: s.children.map(asText) } : {}) }));
}

export function openTemplate(rec: TemplateRecord): void {
  const { package: pkg } = rec;
  editingTemplate.set(rec);
  savedPageId.set('');
  templateDescription.set(pkg.description ?? '');
  const base = defaultPageConfig();
  config.set({ ...base, ...lookPatch(base, pkg.look), kind: pkg.kind, page_title: rec.name,
               layout: { aside: pkg.layout.aside, sections: asText(pkg.layout.sections) } });
  openInBestView(get(config));
  templateSaveState.set({ saving: false, saved: false, problems: [] });
}

export async function saveTemplate(): Promise<void> {
  const rec = get(editingTemplate);
  if (!rec) return;
  const cfg = get(config);
  templateSaveState.set({ saving: true, saved: false, problems: [] });
  try {
    const saved = await updateTemplate(rec.id, { name: cfg.page_title.trim() || rec.name, description: get(templateDescription),
      kind: cfg.kind ?? 'content', layout: { aside: cfg.layout?.aside ?? 'hidden', sections: cfg.layout?.sections ?? [] }, look: lookOf(cfg) });
    editingTemplate.set(saved);
    templateSaveState.set({ saving: false, saved: true, problems: [] });
  } catch (e) {
    templateSaveState.set({ saving: false, saved: false,
      problems: e instanceof TemplateProblemsError ? e.problems : [e instanceof Error ? e.message : String(e)] });
  }
}
