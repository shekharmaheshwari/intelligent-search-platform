// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

/**
 * The pipeline editor's working copy and every edit to it, as pure functions.
 *
 * A draft keeps fixed filters as the text the admin typed and takes tab order
 * from the array order, so editing never mangles input; ``toBody`` converts
 * it to the API shape and reports what must be fixed first. The backend
 * re-validates everything, so these checks only catch the common mistakes early.
 */
import { formatFixedFilter, parseFixedFilter } from './fixedFilter';
import {
  ALL_TAB, DEFAULT_SETTINGS,
  type CardRole, type PipelineBody, type PipelineRecord, type PipelineSettings,
} from './types';

export interface SourceDraft {
  index_id: string;
  label: string;
  enabled: boolean;
  fixedFilterText: string;
  card_mapping: Partial<Record<CardRole, string>>;
}

export interface PipelineDraft {
  name: string;
  slug: string;
  description: string;
  sources: SourceDraft[];
  settings: PipelineSettings;
}

const SLUG = /^[a-z0-9][a-z0-9-]{0,62}$/;

export function slugify(name: string): string {
  return name.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 63);
}

export function emptyDraft(): PipelineDraft {
  return { name: '', slug: '', description: '', sources: [], settings: { ...DEFAULT_SETTINGS } };
}

export function fromRecord(r: PipelineRecord): PipelineDraft {
  return {
    name: r.name,
    slug: r.slug,
    description: r.description,
    settings: { ...DEFAULT_SETTINGS, ...r.settings },
    sources: [...r.sources]
      .sort((a, b) => a.position - b.position)
      .map(s => ({
        index_id: s.index_id, label: s.label, enabled: s.enabled,
        fixedFilterText: formatFixedFilter(s.fixed_filter), card_mapping: { ...s.card_mapping },
      })),
  };
}

/** The API body, or the errors to fix first. */
export function toBody(d: PipelineDraft): { body: PipelineBody | null; errors: string[] } {
  const errors: string[] = [];
  if (!d.name.trim()) errors.push('Name is required');
  if (!SLUG.test(d.slug)) errors.push('Slug must be lowercase letters, digits and dashes');
  const labels = d.sources.map(s => s.label.trim().toLowerCase());
  if (labels.some(l => !l)) errors.push('Every source needs a tab label');
  else if (new Set(labels).size !== labels.length) errors.push('Tab labels must be unique');

  if (!d.settings.show_all_tab && !d.sources.some(s => s.enabled)) {
    errors.push('Enable a source or show the All tab');
  }

  const sources = d.sources.map((s, position) => {
    const { value, error } = parseFixedFilter(s.fixedFilterText);
    if (error) errors.push(`${s.label || s.index_id}: fixed filter — ${error}`);
    const card_mapping = Object.fromEntries(
      Object.entries(s.card_mapping).map(([k, v]) => [k, (v ?? '').trim()]).filter(([, v]) => v),
    );
    return { index_id: s.index_id, label: s.label.trim(), position, enabled: s.enabled,
             fixed_filter: value, card_mapping };
  });
  if (errors.length) return { body: null, errors };
  return {
    body: { name: d.name.trim(), slug: d.slug, description: d.description, sources, settings: d.settings },
    errors,
  };
}

/** True when the draft would save something different from ``saved``. */
export function isDirty(d: PipelineDraft, saved: PipelineRecord | null): boolean {
  const base = saved ? fromRecord(saved) : emptyDraft();
  return JSON.stringify(d) !== JSON.stringify(base);
}

// ── Edits (each returns a new draft) ────────────────────────────────────────

/** Renaming also renames the slug while the slug still follows the name. */
export function setName(d: PipelineDraft, name: string): PipelineDraft {
  const follows = d.slug === slugify(d.name);
  return { ...d, name, slug: follows ? slugify(name) : d.slug };
}

export function setField(d: PipelineDraft, field: 'slug' | 'description', value: string): PipelineDraft {
  return { ...d, [field]: value };
}

export function addSource(d: PipelineDraft, index: { id: string; name: string }): PipelineDraft {
  if (d.sources.some(s => s.index_id === index.id)) return d;
  const taken = new Set(d.sources.map(s => s.label.toLowerCase()));
  let label = index.name.slice(0, 40);
  for (let n = 2; taken.has(label.toLowerCase()); n++) label = `${index.name.slice(0, 36)} ${n}`;
  return fixDefault({
    ...d,
    sources: [...d.sources, { index_id: index.id, label, enabled: true, fixedFilterText: '', card_mapping: {} }],
  });
}

export function removeSource(d: PipelineDraft, indexId: string): PipelineDraft {
  return fixDefault({ ...d, sources: d.sources.filter(s => s.index_id !== indexId) });
}

/** Move a source one step earlier (-1) or later (+1) in tab order. */
export function moveSource(d: PipelineDraft, indexId: string, delta: -1 | 1): PipelineDraft {
  const i = d.sources.findIndex(s => s.index_id === indexId);
  const j = i + delta;
  if (i < 0 || j < 0 || j >= d.sources.length) return d;
  const sources = [...d.sources];
  [sources[i], sources[j]] = [sources[j], sources[i]];
  return { ...d, sources };
}

export function updateSource(d: PipelineDraft, indexId: string, patch: Partial<SourceDraft>): PipelineDraft {
  return fixDefault({
    ...d,
    sources: d.sources.map(s => (s.index_id === indexId ? { ...s, ...patch } : s)),
  });
}

export function setCardField(d: PipelineDraft, indexId: string, role: CardRole, path: string): PipelineDraft {
  return {
    ...d,
    sources: d.sources.map(s => (s.index_id === indexId
      ? { ...s, card_mapping: { ...s.card_mapping, [role]: path } } : s)),
  };
}

export function setSettings(d: PipelineDraft, patch: Partial<PipelineSettings>): PipelineDraft {
  return fixDefault({ ...d, settings: { ...d.settings, ...patch } });
}

/** Tabs a shopper can land on first: All (if shown) and enabled sources. */
export function defaultTabOptions(d: PipelineDraft): Array<{ key: string; label: string }> {
  const opts = d.sources.filter(s => s.enabled).map(s => ({ key: s.index_id, label: s.label || s.index_id }));
  return d.settings.show_all_tab ? [{ key: ALL_TAB, label: 'All' }, ...opts] : opts;
}

/** Keep the default tab valid after any edit that could invalidate it. */
function fixDefault(d: PipelineDraft): PipelineDraft {
  const keys = defaultTabOptions(d).map(o => o.key);
  if (keys.includes(d.settings.default_tab) || !keys.length) return d;
  return { ...d, settings: { ...d.settings, default_tab: keys[0] } };
}
