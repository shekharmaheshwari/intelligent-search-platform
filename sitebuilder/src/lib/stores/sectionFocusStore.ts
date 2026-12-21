// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * The section being edited: open in the Sections panel and outlined on the page
 * preview. Chosen from either side.
 */
import { writable } from 'svelte/store';
import type { Section } from '../layout/schema.js';

export const selectedSection = writable<string | null>(null);

/** The top-level section that is `id`, or that holds it in one of its columns. */
export function topLevelOf(sections: Section[], id: string | null): string | null {
  return sections.find(s => s.id === id || s.children?.flat().some(c => c.id === id))?.id ?? null;
}
