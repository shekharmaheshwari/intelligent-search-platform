// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import {
  addSource, defaultTabOptions, emptyDraft, fromRecord, isDirty, moveSource, removeSource,
  setCardField, setName, setSettings, slugify, toBody, updateSource, type PipelineDraft,
} from '../../../src/features/pipelines/draft';
import { DEFAULT_SETTINGS, type PipelineRecord } from '../../../src/features/pipelines/types';

const record: PipelineRecord = {
  id: 'p1', version: 'v1', name: 'Mobile Store', slug: 'mobile-store', description: '',
  settings: { ...DEFAULT_SETTINGS, default_tab: 'acc' },
  sources: [
    { index_id: 'acc', label: 'Accessories', position: 1, enabled: true, fixed_filter: { in_stock: ['true'] }, card_mapping: { title: 'name' } },
    { index_id: 'phones', label: 'Phones', position: 0, enabled: true, fixed_filter: {}, card_mapping: {} },
  ],
};

function withSources(): PipelineDraft {
  let d = setName(emptyDraft(), 'Mobile Store');
  d = addSource(d, { id: 'phones', name: 'Phones' });
  return addSource(d, { id: 'acc', name: 'Accessories' });
}

describe('draft ↔ record', () => {
  it('orders sources by position and keeps filters as text', () => {
    const d = fromRecord(record);
    expect(d.sources.map(s => s.index_id)).toEqual(['phones', 'acc']);
    expect(d.sources[1].fixedFilterText).toBe('in_stock:=true');
    expect(isDirty(d, record)).toBe(false);
    expect(isDirty(updateSource(d, 'acc', { label: 'Extras' }), record)).toBe(true);
  });

  it('builds the API body with positions from tab order', () => {
    const d = moveSource(fromRecord(record), 'acc', -1);
    const { body, errors } = toBody(d);
    expect(errors).toEqual([]);
    expect(body!.sources.map(s => [s.index_id, s.position])).toEqual([['acc', 0], ['phones', 1]]);
    expect(body!.sources[0].fixed_filter).toEqual({ in_stock: ['true'] });
  });

  it('drops empty card mappings and trims labels', () => {
    let d = setCardField(withSources(), 'phones', 'title', '  display ');
    d = setCardField(d, 'phones', 'price', '   ');
    d = updateSource(d, 'phones', { label: ' Phones ' });
    const phones = toBody(d).body!.sources[0];
    expect(phones.card_mapping).toEqual({ title: 'display' });
    expect(phones.label).toBe('Phones');
  });

  it('reports what must be fixed before saving', () => {
    let d = updateSource(withSources(), 'acc', { label: 'phones', fixedFilterText: 'brand=x' });
    d = { ...d, name: ' ', slug: 'Bad Slug' };
    const { body, errors } = toBody(d);
    expect(body).toBeNull();
    expect(errors).toEqual([
      'Name is required',
      'Slug must be lowercase letters, digits and dashes',
      'Tab labels must be unique',
      expect.stringMatching(/^phones: fixed filter/),
    ]);
    expect(toBody(setSettings(updateSource(withSources(), 'phones', { enabled: false }), { show_all_tab: false }))
      .errors).toEqual([]);
    const allOff = updateSource(updateSource(withSources(), 'phones', { enabled: false }), 'acc', { enabled: false });
    expect(toBody(setSettings(allOff, { show_all_tab: false })).errors).toContain('Enable a source or show the All tab');
  });
});

describe('edits', () => {
  it('slug follows the name until edited by hand', () => {
    let d = setName(emptyDraft(), 'Mobile Store!');
    expect(d.slug).toBe('mobile-store');
    d = { ...d, slug: 'custom' };
    expect(setName(d, 'Other').slug).toBe('custom');
    expect(slugify('  Ünïcode — Shop  ')).toBe('unicode-shop');
  });

  it('adds each source once with a unique label', () => {
    let d = withSources();
    expect(addSource(d, { id: 'phones', name: 'Phones' })).toBe(d);
    d = addSource(d, { id: 'phones2', name: 'Phones' });
    expect(d.sources.map(s => s.label)).toEqual(['Phones', 'Accessories', 'Phones 2']);
  });

  it('moves within bounds only', () => {
    const d = withSources();
    expect(moveSource(d, 'phones', -1)).toBe(d);
    expect(moveSource(d, 'acc', 1)).toBe(d);
    expect(moveSource(d, 'phones', 1).sources.map(s => s.index_id)).toEqual(['acc', 'phones']);
  });

  it('keeps the default tab valid when sources or the All tab change', () => {
    let d = setSettings(withSources(), { default_tab: 'acc' });
    d = updateSource(d, 'acc', { enabled: false });
    expect(d.settings.default_tab).toBe('all');
    d = setSettings(d, { show_all_tab: false });
    expect(d.settings.default_tab).toBe('phones');
    d = removeSource(d, 'phones');
    expect(defaultTabOptions(d)).toEqual([]);
    d = setSettings(d, { show_all_tab: true });
    expect(d.settings.default_tab).toBe('all');
  });
});
