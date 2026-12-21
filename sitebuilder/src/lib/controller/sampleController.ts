// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Sample (placeholder) sections from templates and themes: drawn in the preview,
 * left out of the published page until edited or accepted as they are.
 */
import { derived } from 'svelte/store';
import { config } from '../stores/builderStore.js';
import type { Section } from '../layout/schema.js';
import { update } from './layoutController.js';

/** Shown sections still holding sample text, including those inside columns. */
export function findSamples(sections: Section[]): Section[] {
  return sections.filter(s => s.visible)
    .flatMap(s => [...(s.placeholder ? [s] : []), ...findSamples((s.children ?? []).flat())]);
}

export const sampleSections = derived(config, $c => findSamples($c.layout?.sections ?? []));

function accept(sections: Section[], which: (s: Section) => boolean): Section[] {
  return sections.map(s => ({
    ...s,
    ...(s.placeholder && which(s) ? { placeholder: false } : {}),
    ...(s.children ? { children: s.children.map(col => accept(col, which)) } : {}),
  }));
}

/** Keep one section's sample text as the page's own, so it publishes. */
export const useSample     = (id: string) => update(list => accept(list, s => s.id === id));
export const useAllSamples = () => update(list => accept(list, () => true));
