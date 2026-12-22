// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Apply a page template to the draft: it becomes a content page with the template's layout. */
import { get, writable } from 'svelte/store';
import { config, patchConfig } from '../stores/builderStore.js';
import { layoutProblems } from '../layout/validate.js';
import { templateSections, type TemplateId } from '../templates/pageTemplates.js';
import { builtinRef, savedRef, type TemplateRecord } from '../templates/templatePackage.js';
import type { Section } from '../layout/schema.js';
import { lookPatch } from '../templates/templateLook.js';

export const templateErrors = writable<string[]>([]);

export function applyTemplate(id: TemplateId): boolean {
  const cfg = get(config);
  const sections = templateSections(id, !!cfg.site_id);
  const problems = layoutProblems(sections, 'content');
  templateErrors.set(problems);
  if (problems.length) return false;
  patchConfig({ kind: 'content', index_id: '', pipeline_id: '', layout: { aside: 'hidden', sections }, template_id: builtinRef(id) });
  return true;
}

const SHARED = ['announcement', 'header', 'footer'];

/**
 * A saved template, by the same rules as the built-in ones: in a site the site's
 * shared sections are left out; out of a site product rails are (they need the
 * site's source). A search template keeps the page's index or pipeline.
 */
export function applySavedTemplate(rec: TemplateRecord): boolean {
  const cfg = get(config);
  const { kind, layout } = rec.package;
  const sections: Section[] = structuredClone(layout.sections)
    .filter(s => (cfg.site_id ? !SHARED.includes(s.type) : s.type !== 'product-rail'));
  const problems = layoutProblems(sections, kind);
  templateErrors.set(problems);
  if (problems.length) return false;
  patchConfig({ ...lookPatch(cfg, rec.package.look), kind, layout: { aside: layout.aside, sections }, template_id: savedRef(rec.id),
                ...(kind === 'content' ? { index_id: '', pipeline_id: '', tabs: {} } : {}) });
  return true;
}
