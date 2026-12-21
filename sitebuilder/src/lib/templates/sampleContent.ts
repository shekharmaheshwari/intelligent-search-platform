// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Sample content for a section added on the page, so there is something to see
 * and click. Taken from the page templates; marked `placeholder` like theirs.
 */
import type { Section, SectionType } from '../layout/schema.js';
import { PAGE_TEMPLATES } from './pageTemplates.js';

const TEXT = { markdown: '## New text\n\nWrite something here.' };

export function withSample(section: Section): Section {
  const type: SectionType = section.type;
  if (type === 'spacer') return section;
  if (type === 'columns') {
    const children = (section.children ?? []).map((_, i): Section[] => {
      const id = `${section.id}-content${i ? `-${i + 1}` : ''}`;
      return [{ id, role: id, type: 'content', visible: true, content: { ...TEXT }, placeholder: true, style: { variant: 'markdown', settings: {} } }];
    });
    return { ...section, children };
  }
  const found = PAGE_TEMPLATES.flatMap(t => t.build()).find(s => s.type === type && s.placeholder);
  return { ...section, content: found ? structuredClone(found.content) : { ...TEXT }, placeholder: true };
}
