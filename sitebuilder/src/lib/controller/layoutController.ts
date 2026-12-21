// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Sections editor actions on the draft page's `layout` (docs/style.md §2).
 * A page without a layout is drawn from its blocks; "customise" copies that into
 * an explicit layout, "reset" goes back. Every change is checked with the same
 * rules the backend applies; a change that would break them is refused and the
 * reasons are kept in `layoutErrors`.
 */
import { derived, get, writable } from 'svelte/store';
import { config, patchConfig } from '../stores/builderStore.js';
import { layoutFromLegacy } from '../layout/legacy.js';
import { canAdd, layoutProblems } from '../layout/validate.js';
import { LAYOUT_RULES, type AsidePosition, type PageLayout, type Region, type Section, type SectionType } from '../layout/schema.js';
import { withDefaults } from '../types.js';

/** Why the last change was refused (empty after a good change). */
export const layoutErrors = writable<string[]>([]);

/** The draft's explicit layout, or null while it follows the blocks. */
export const draftLayout = derived(config, $c => $c.layout ?? null);

function commit(next: PageLayout): boolean {
  const problems = layoutProblems(next.sections, get(config).kind ?? 'search');
  layoutErrors.set(problems);
  if (problems.length) return false;
  patchConfig({ layout: next });
  return true;
}

function current(): PageLayout {
  const cfg = get(config);
  return cfg.layout ?? layoutFromLegacy(withDefaults(cfg));
}

export function update(fn: (sections: Section[]) => Section[], aside?: AsidePosition): boolean {
  const layout = current();
  return commit({ aside: aside ?? layout.aside, sections: fn(layout.sections.map(s => ({ ...s }))) });
}

/** Start editing sections, from what the page shows now. */
export function customiseLayout(): void {
  layoutErrors.set([]);
  patchConfig({ layout: structuredClone(current()) });
}

/** Back to the automatic layout built from the blocks and theme settings. */
export function resetLayout(): void {
  layoutErrors.set([]);
  patchConfig({ layout: null });
}

export function setAside(aside: AsidePosition): boolean {
  return update(s => s, aside);
}

function uniqueId(sections: Section[], base: string): string {
  const ids = new Set(sections.map(s => s.id));
  if (!ids.has(base)) return base;
  let n = 2;
  while (ids.has(`${base}-${n}`)) n++;
  return `${base}-${n}`;
}

/** Types that can be added to `region` now. */
export function addableTypes(region: Region): SectionType[] {
  const sections = current().sections;
  return (Object.keys(LAYOUT_RULES.types) as SectionType[])
    .filter(t => canAdd(sections, t, region, get(config).kind ?? 'search'));
}

export function addSection(type: SectionType, region: Region): string | null {
  const spec = LAYOUT_RULES.types[type];
  const variant = Object.entries(spec.variant_regions ?? {}).find(([, rs]) => rs.includes(region))?.[0] ?? spec.variants[0];
  let id = '';
  const ok = update(sections => {
    // Singletons take their type as role; repeatable ones get a numbered role.
    id = uniqueId(sections, type);
    const section: Section = { id, role: id, type, region, visible: true, content: {}, style: { variant, settings: {} } };
    if (spec.container) section.children = [[], []];
    const lastInRegion = sections.map(s => s.region).lastIndexOf(region);
    sections.splice(lastInRegion + 1, 0, section);
    return sections;
  });
  return ok ? id : null;
}

/** Structural sections (results, filters) can be hidden but not removed. */
export function canRemove(section: Section): boolean {
  return !LAYOUT_RULES.structural_roles.includes(section.role);
}

export function removeSection(id: string): boolean {
  return update(sections => sections.filter(s => s.id !== id || !canRemove(s)));
}

/** Move a section up or down within its region. */
export function moveSection(id: string, by: -1 | 1): boolean {
  return update(sections => {
    const i = sections.findIndex(s => s.id === id);
    if (i < 0) return sections;
    let j = i + by;
    while (j >= 0 && j < sections.length && sections[j].region !== sections[i].region) j += by;
    if (j < 0 || j >= sections.length) return sections;
    [sections[i], sections[j]] = [sections[j], sections[i]];
    return sections;
  });
}

/** Move a section to another region (where its type and variant allow). */
export function moveToRegion(id: string, region: Region): boolean {
  return update(sections => {
    const i = sections.findIndex(s => s.id === id);
    if (i < 0) return sections;
    const [s] = sections.splice(i, 1);
    const at = sections.map(x => x.region).lastIndexOf(region);
    sections.splice(at + 1, 0, { ...s, region });
    return sections;
  });
}

/** Change one section, at the top level or inside columns. */
function edit(id: string, fn: (s: Section) => Section): boolean {
  const walk = (list: Section[]): Section[] => list.map(s => (s.id === id ? fn(s)
    : s.children ? { ...s, children: s.children.map(walk) } : s));
  return update(walk);
}

export const setVisible  = (id: string, visible: boolean) => edit(id, s => ({ ...s, visible }));
export const setVariant  = (id: string, variant: string) => edit(id, s => ({ ...s, style: { ...s.style, variant } }));
export const setRole     = (id: string, role: string) => edit(id, s => ({ ...s, role }));

/** Set (or with `undefined`, clear) content fields. */
export function patchContent(id: string, patch: Record<string, unknown>): boolean {
  // Editing sample content makes it the page's own, so it publishes.
  return edit(id, s => ({ ...s, placeholder: false, content: prune({ ...s.content, ...patch }) }));
}

export function patchSettings(id: string, patch: Record<string, unknown>): boolean {
  return edit(id, s => ({ ...s, style: { ...s.style, settings: prune({ ...s.style.settings, ...patch }) } }));
}

function prune(o: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined && v !== ''));
}
