// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
import { get } from 'svelte/store';
import {
  config, savedPageId, saving, saveError, ispIndexes, ispPipelines, indexFields, pipelineTabs, patchConfig,
} from '../stores/builderStore.js';
import { fetchIndexes, fetchIndexFields } from '../repository/ispRepository.js';
import { fetchPipelinePublic, fetchPipelines } from '../repository/pipelineRepository.js';
import { PipelineSearchProvider } from '../search/PipelineSearchProvider.js';
import { sourcePatch, type SourceChoice } from '../search/sourceChoice.js';
import { createPage, updatePage, fetchPages, deletePage as repoDeletePage } from '../repository/pagesRepository.js';
import type { FieldConfig, PageRecord } from '../types.js';

export async function loadIndexes(): Promise<void> {
  ispIndexes.set(await fetchIndexes());
}

/** Pipelines a page can be built on. Older ISP builds have none — not an error. */
export async function loadPipelines(): Promise<void> {
  try { ispPipelines.set(await fetchPipelines()); } catch { ispPipelines.set([]); }
}

let fieldsSeq = 0;

/**
 * Load the index's fields (card-field dropdowns and the facet list) without
 * touching the page's saved choices. Ignores a response that a newer call overtook.
 */
export async function loadIndexFields(id: string): Promise<FieldConfig[]> {
  const seq = ++fieldsSeq;
  indexFields.set([]);
  let fields: FieldConfig[] = [];
  if (id) {
    try { fields = await fetchIndexFields(id); } catch { fields = []; }
  }
  if (seq === fieldsSeq) indexFields.set(fields);
  return fields;
}

/**
 * A pipeline's "fields" for the builder: the facets every source shares (the
 * only ones the merged results can be filtered by). Card fields come from the
 * pipeline's own per-source mapping, so there is nothing else to pick.
 */
export async function loadPipelineFields(id: string): Promise<FieldConfig[]> {
  const seq = ++fieldsSeq;
  indexFields.set([]);
  pipelineTabs.set([]);
  let fields: FieldConfig[] = [];
  let tabs: string[] = [];
  try {
    const [facets, info] = await Promise.all([
      new PipelineSearchProvider(id).baseFacets(null),
      fetchPipelinePublic(id),
    ]);
    fields = Object.keys(facets).map(name => ({ name, type: 'string', searchable: false, facet: true }));
    tabs = info.tabs.map(t => t.label);
  } catch { /* pipeline gone or ISP unreachable */ }
  if (seq === fieldsSeq) {
    indexFields.set(fields);
    pipelineTabs.set(tabs);
  }
  return fields;
}

/** Fields for whatever the page is built on (keeps the page's saved choices). */
export function loadSourceFields(cfg: { index_id: string; pipeline_id: string }): Promise<FieldConfig[]> {
  if (cfg.pipeline_id) return loadPipelineFields(cfg.pipeline_id);
  pipelineTabs.set([]);
  return loadIndexFields(cfg.index_id);
}

/** Picking another index or pipeline: load its fields and default to all of its facets. */
export async function onSourceChange(choice: SourceChoice): Promise<void> {
  const patch = sourcePatch(choice);
  patchConfig(patch);
  const fields = await loadSourceFields(patch);
  patchConfig({ facets: fields.filter(f => f.facet).map(f => f.name) });
}

/** Picking a different index (kept for links that open the builder on an index). */
export function onIndexChange(id: string): Promise<void> {
  return onSourceChange(id ? { kind: 'index', id } : null);
}

export async function loadAllPages(): Promise<PageRecord[]> {
  return fetchPages();
}

export async function publish(): Promise<PageRecord> {
  saving.set(true);
  saveError.set('');
  try {
    const id  = get(savedPageId);
    const cfg = get(config);
    let record: PageRecord;
    if (id) {
      record = await updatePage(id, cfg);
    } else {
      record = await createPage(cfg);
      savedPageId.set(record.id);
    }
    return record;
  } catch (e: any) {
    saveError.set(e.message);
    throw e;
  } finally {
    saving.set(false);
  }
}

export async function removePage(id: string): Promise<void> {
  await repoDeletePage(id);
  if (get(savedPageId) === id) savedPageId.set('');
}
