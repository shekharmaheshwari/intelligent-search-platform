// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Editing on the page preview: what the toolbar on the selected section offers,
 * and doing it. The same actions and rules as the Sections panel.
 */
import { get } from 'svelte/store';
import { config } from '../stores/builderStore.js';
import { selectedSection, topLevelOf } from '../stores/sectionFocusStore.js';
import { typeLabel } from '../layout/fields.js';
import { withSample } from '../templates/sampleContent.js';
import { editingTemplate } from './templateEditController.js';
import type { Section, SectionType } from '../layout/schema.js';
import type { PageConfig } from '../types.js';
import { addSection, addableTypes, canRemove, moveSection, removeSection, update } from './layoutController.js';
import { addChild, columnTypes, moveChild, removeChild } from './columnsController.js';

export interface SectionTools {
  label:  string;
  up:     boolean;
  down:   boolean;
  remove: boolean;
  add:    { type: SectionType; label: string }[];
}
export type PageAction = { action: 'up' | 'down' | 'remove' } | { action: 'add'; type: SectionType };

interface Place { section: Section; parent: string | null; column: number; siblings: Section[] }

/** Where a section is: in a region of the page, or in a column of `parent`. */
function locate(sections: Section[], id: string | null): Place | null {
  const top = sections.find(s => s.id === topLevelOf(sections, id));
  if (!top) return null;
  if (top.id === id) return { section: top, parent: null, column: -1, siblings: sections.filter(s => s.region === top.region) };
  const column = top.children!.findIndex(c => c.some(s => s.id === id));
  const siblings = top.children![column];
  return { section: siblings.find(s => s.id === id)!, parent: top.id, column, siblings };
}

export function toolsFor(cfg: PageConfig, id: string | null, sharedTypes: string[] = []): SectionTools | null {
  const at = locate(cfg.layout?.sections ?? [], id);
  if (!at) return null;
  const i = at.siblings.indexOf(at.section);
  const types = at.parent ? columnTypes() : addableTypes(at.section.region!);
  return {
    label: typeLabel(at.section.type), up: i > 0, down: i < at.siblings.length - 1,
    remove: !!at.parent || canRemove(at.section),
    add: types.filter(t => !sharedTypes.includes(t)).map(type => ({ type, label: typeLabel(type) })),
  };
}

/** Put `newId` right after `id`, with sample content. */
function place(list: Section[], id: string, newId: string): Section[] {
  const added = list.find(s => s.id === newId);
  if (!added) return list;
  const rest = list.filter(s => s !== added);
  const sample = withSample(added);
  // In a template all text is the template's own (ISP marks it as sample on save).
  rest.splice(rest.findIndex(s => s.id === id) + 1, 0, get(editingTemplate) ? { ...sample, placeholder: false } : sample);
  return rest;
}

export function addAfter(id: string, type: SectionType): string | null {
  const at = locate(get(config).layout?.sections ?? [], id);
  if (!at) return null;
  const newId = at.parent ? addChild(at.parent, at.column, type) : addSection(type, at.section.region!);
  if (!newId) return null;
  update(list => (at.parent
    ? list.map(s => (s.id === at.parent ? { ...s, children: s.children!.map((c, i) => (i === at.column ? place(c, id, newId) : c)) } : s))
    : place(list, id, newId)));
  selectedSection.set(newId);
  return newId;
}

export function runPageAction(id: string, a: PageAction, confirmed: (question: string) => boolean): void {
  const at = locate(get(config).layout?.sections ?? [], id);
  if (!at) return;
  if (a.action === 'add') { addAfter(id, a.type); return; }
  if (a.action === 'remove') {
    if (!at.section.placeholder && !confirmed(`Remove this ${typeLabel(at.section.type)} section? Its content is lost.`)) return;
    if (at.parent) removeChild(at.parent, id); else removeSection(id);
    selectedSection.set(null);
    return;
  }
  const by = a.action === 'up' ? -1 : 1;
  if (at.parent) moveChild(at.parent, id, by); else moveSection(id, by);
}
