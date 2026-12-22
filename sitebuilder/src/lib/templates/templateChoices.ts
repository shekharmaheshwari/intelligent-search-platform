// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * The templates a new page can start from (blank search page, built-in, saved),
 * and the builder address that starts one: `/builder?start=<ref>&site=<id>&title=<name>`.
 */
import type { PageKind } from '../layout/schema.js';
import { PAGE_TEMPLATES } from './pageTemplates.js';
import { builtinRef, savedRef, type TemplateRecord } from './templatePackage.js';

export interface TemplateChoice { ref: string; name: string; description: string; builtin: boolean; kind: PageKind }

/** A search page with no template: pick its index or pipeline in the builder. */
export const BLANK: TemplateChoice = { ref: '', name: 'Blank search page', builtin: true, kind: 'search',
  description: 'Search results from an index or pipeline you choose.' };

export function templateChoices(saved: TemplateRecord[]): TemplateChoice[] {
  return [
    BLANK,
    ...saved.map(t => ({ ref: savedRef(t.id), name: t.name, description: t.package.description ?? '', builtin: false, kind: t.package.kind })),
    ...PAGE_TEMPLATES.map(t => ({ ref: builtinRef(t.id), name: t.label, description: t.description, builtin: true, kind: 'content' as const })),
  ];
}

export function newPageUrl(o: { ref?: string; siteId?: string; title?: string }): string {
  const q = new URLSearchParams();
  if (o.ref)    q.set('start', o.ref);
  if (o.siteId) q.set('site', o.siteId);
  if (o.title?.trim()) q.set('title', o.title.trim());
  const s = q.toString();
  return s ? `/builder?${s}` : '/builder';
}
