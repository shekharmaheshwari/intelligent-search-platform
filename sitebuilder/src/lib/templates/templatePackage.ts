// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Saved page templates: the sections a new page starts with, for one page kind,
 * and their look (colours, type, CSS/SCSS — templateLook.ts). No source (that's
 * the page's). ISP keeps their text as sample text, so a page shows it only once
 * edited or kept.
 */
import type { AsidePosition, PageKind, Section } from '../layout/schema.js';
import type { TemplateLook } from './templateLook.js';

export interface TemplatePackage {
  format?:      number;
  name:         string;
  description?: string;
  kind:         PageKind;
  layout:       { aside: AsidePosition; sections: Section[] };
  look?:        TemplateLook | null;
}

export interface TemplateRecord { id: string; name: string; package: TemplatePackage; created_at: string; updated_at: string }

/** What a page stores in `template_id`: a built-in template or a saved one. */
export const builtinRef = (id: string) => `builtin:${id}`;
export const savedRef   = (id: string) => `saved:${id}`;
export function parseRef(ref: string | undefined): { kind: 'builtin' | 'saved'; id: string } | null {
  const m = /^(builtin|saved):(.+)$/.exec(ref ?? '');
  return m ? { kind: m[1] as 'builtin' | 'saved', id: m[2] } : null;
}

/** Template editing happens in the builder; this opens one there. */
export const editTemplateUrl = (id: string) => `/builder?template=${encodeURIComponent(id)}`;
