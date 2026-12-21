// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Links that sections render: content is page-owned, so only safe targets reach href. */

export interface SectionLink { label: string; url: string }

const SAFE = /^(https?:\/\/[^\s]+|\/(?!\/)[^\s]*|#[\w-]*|mailto:[^\s]+)$/i;

/** http(s), a site path, an in-page anchor or mailto:, else '' (rendered as text). */
export function safeHref(url: unknown): string {
  return typeof url === 'string' && SAFE.test(url.trim()) ? url.trim() : '';
}

/** `[{label, url}]` from section content, dropping entries without a label. */
export function linksFrom(value: unknown, max = 12): SectionLink[] {
  if (!Array.isArray(value)) return [];
  return value
    .map(v => (typeof v === 'object' && v ? { label: String((v as any).label ?? '').trim(), url: safeHref((v as any).url) } : null))
    .filter((v): v is SectionLink => !!v?.label)
    .slice(0, max);
}
