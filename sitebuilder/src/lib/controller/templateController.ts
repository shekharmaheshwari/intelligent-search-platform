// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Apply a page template to the draft: it becomes a content page with the template's layout. */
import { get, writable } from 'svelte/store';
import { config, patchConfig } from '../stores/builderStore.js';
import { layoutProblems } from '../layout/validate.js';
import { templateSections, type TemplateId } from '../templates/pageTemplates.js';

export const templateErrors = writable<string[]>([]);

export function applyTemplate(id: TemplateId): boolean {
  const cfg = get(config);
  const sections = templateSections(id, !!cfg.site_id);
  const problems = layoutProblems(sections, 'content');
  templateErrors.set(problems);
  if (problems.length) return false;
  patchConfig({ kind: 'content', index_id: '', pipeline_id: '', layout: { aside: 'hidden', sections } });
  return true;
}
