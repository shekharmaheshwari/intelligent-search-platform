// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Product page designer actions: load ISP's fields and edit the design in the page config. */
import { get } from 'svelte/store';
import { config } from '../stores/builderStore.js';
import { fetchPdpSource } from './pdpRepository.js';
import { mergeDesign, withDesign } from './pdpDesign.js';
import { placeItem, removeItem, setLook, setWidth } from './pdpGrid.js';
import { setItemLook, type LookDevice } from './pdpLook.js';
import { pdpDesign, pdpIndexId, pdpLookTarget, pdpSource, previewDocId } from './pdpStore.js';
import type { LookRef, PdpDesign, PdpEdit, PdpLook, PdpPlacement, PdpRow } from './pdpTypes.js';

let loadSeq = 0;

/** Load the fields ISP returns for an index; a slower, older load never overwrites a newer one. */
export async function loadPdpSource(indexId: string): Promise<void> {
  const seq = ++loadSeq;
  previewDocId.set('');
  if (!indexId) {
    pdpSource.set({ indexId: '', enabled: false, fields: [], sampleId: '', loading: false, error: '' });
    return;
  }
  pdpSource.update(s => ({ ...s, indexId, loading: true, error: '' }));
  try {
    const src = await fetchPdpSource(indexId);
    if (seq !== loadSeq) return;
    pdpSource.set({ ...src, indexId, loading: false, error: '' });
    syncFields();
  } catch (e) {
    if (seq !== loadSeq) return;
    pdpSource.set({
      indexId, enabled: false, fields: [], sampleId: '', loading: false,
      error: e instanceof Error ? e.message : 'Could not load the product fields',
    });
  }
}

/** Patch the design of the index being designed. */
export function patchDesign(patch: Partial<PdpDesign>): void {
  const indexId = get(pdpIndexId);
  if (!indexId) return;
  config.update(c => withDesign(c, indexId, { ...get(pdpDesign), ...patch }));
}

export function setFields(fields: PdpPlacement[]): void {
  patchDesign({ fields });
}

export function setRows(rows: PdpRow[]): void {
  patchDesign({ rows });
}

/** Line the design's fields up with what ISP returns now (adds new ones, drops removed ones). */
export function syncFields(): void {
  const src = get(pdpSource);
  if (!src.enabled || src.indexId !== get(pdpIndexId)) return;
  const design = get(pdpDesign);
  const merged = mergeDesign(design, src.fields);
  // Looks too: a style left on a field ISP stopped returning would make the page fail to save.
  const looks = merged.looks ?? {};
  if (JSON.stringify([merged.fields, merged.rows, looks]) !== JSON.stringify([design.fields, design.rows, design.looks ?? {}])) {
    patchDesign({ fields: merged.fields, rows: merged.rows, looks });
  }
}

/** Apply a drag made in the preview to the design being edited (ignored if it is for another index). */
export function applyPdpEdit(indexId: string, edit: PdpEdit): void {
  if (!indexId || indexId !== get(pdpIndexId)) return;
  const rows = get(pdpDesign).rows;
  if (edit.kind === 'place' && typeof edit.id === 'string') setRows(placeItem(rows, edit.id, edit.to, edit.before));
  else if (edit.kind === 'remove' && typeof edit.id === 'string') setRows(removeItem(rows, edit.id));
  else if (edit.kind === 'settings' && edit.target) pdpLookTarget.set(edit.target);
  else if (edit.kind === 'width') setRows(setWidth(rows, edit.row, edit.cell, edit.width));
}

/** Change the look of what a ⚙ opened. */
export function setLookFor(target: LookRef, patch: Partial<PdpLook>, device: LookDevice = 'desktop'): void {
  const d = get(pdpDesign);
  if (target.kind === 'item') patchDesign({ looks: setItemLook(d.looks, target.id, patch, device) });
  else setRows(setLook(d.rows, target.row, target.kind === 'cell' ? target.cell : null, patch, device));
}
