// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
import { get } from 'svelte/store';
import { config, savedPageId, saving, saveError, ispIndexes, indexFields, patchConfig } from '../stores/builderStore.js';
import { fetchIndexes, fetchIndexFields } from '../repository/ispRepository.js';
import { createPage, updatePage, fetchPages, deletePage as repoDeletePage } from '../repository/pagesRepository.js';
import type { FieldConfig, PageRecord } from '../types.js';

export async function loadIndexes(): Promise<void> {
  ispIndexes.set(await fetchIndexes());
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

/** Picking a different index: load its fields and default to all of its facets. */
export async function onIndexChange(id: string): Promise<void> {
  patchConfig({ index_id: id });
  const fields = await loadIndexFields(id);
  patchConfig({ facets: fields.filter(f => f.facet).map(f => f.name) });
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
