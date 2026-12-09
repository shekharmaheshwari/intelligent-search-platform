// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, fireEvent, screen } from '@testing-library/svelte';
import { get } from 'svelte/store';
import { pipelineRepository } from '../../../src/features/pipelines/PipelineRepository';
import { pipelinesStore } from '../../../src/features/pipelines/pipelines-store';
import { DEFAULT_SETTINGS, type PipelineRecord } from '../../../src/features/pipelines/types';
import PipelinesNav from '../../../src/features/pipelines/components/PipelinesNav.svelte';
import PipelineEditor from '../../../src/features/pipelines/components/PipelineEditor.svelte';
import type { IndexMeta } from '../../../src/lib/types';

const flush = () => new Promise(r => setTimeout(r, 0));

const indexes = [
  { id: 'phones', name: 'Phones', doc_count: 412 },
  { id: 'acc', name: 'Accessories', doc_count: 1286 },
] as unknown as IndexMeta[];

const saved: PipelineRecord = {
  id: 'p1', version: 'v1', name: 'Mobile Store', slug: 'mobile-store', description: '',
  settings: { ...DEFAULT_SETTINGS },
  sources: [{ index_id: 'phones', label: 'Phones', position: 0, enabled: true, fixed_filter: {}, card_mapping: { title: 'display' } }],
};

beforeEach(() => {
  pipelinesStore.reset();
  vi.spyOn(pipelineRepository, 'sampleDocument').mockResolvedValue({ display: 'Aurora X', price: 799 });
  vi.spyOn(pipelineRepository, 'filterableFields').mockResolvedValue(['brand', 'in_stock']);
});
afterEach(() => vi.restoreAllMocks());

describe('PipelinesNav', () => {
  it('lists pipelines with enabled source counts and emits open/create', async () => {
    const { component } = render(PipelinesNav, { pipelines: [saved], selectedId: 'p1' });
    const open = vi.fn();
    const create = vi.fn();
    component.$on('open', e => open(e.detail));
    component.$on('create', create);
    const item = screen.getByRole('button', { name: /Mobile Store/ });
    expect(item.getAttribute('aria-current')).toBe('page');
    expect(item.textContent).toContain('1 source');
    await fireEvent.click(item);
    await fireEvent.click(screen.getByLabelText('New pipeline'));
    expect(open).toHaveBeenCalledWith('p1');
    expect(create).toHaveBeenCalledOnce();
  });

  it('invites creating the first pipeline', () => {
    render(PipelinesNav, { pipelines: [] });
    expect(screen.getByText('Create a pipeline →')).toBeTruthy();
  });
});

describe('PipelineEditor', () => {
  it('builds a new pipeline from sources and creates it', async () => {
    const create = vi.spyOn(pipelineRepository, 'create').mockImplementation(async body => ({ ...body, id: 'n1', version: 'v1' }));
    pipelinesStore.startNew();
    const { component } = render(PipelineEditor, { indexes });
    const savedIds: string[] = [];
    component.$on('saved', e => savedIds.push(e.detail));

    await fireEvent.input(screen.getByPlaceholderText('Mobile Store'), { target: { value: 'Mobile Store' } });
    const picker = screen.getByLabelText('Source to add') as HTMLSelectElement;
    for (const id of ['acc', 'phones']) {
      picker.value = id;
      await fireEvent.change(picker);
      await fireEvent.click(screen.getByText('+ Add source'));
    }
    await fireEvent.click(screen.getByLabelText('Move Phones earlier'));
    // a tab per source, between Sources and Search test
    expect(screen.getAllByRole('tab').map(t => t.textContent?.trim()))
      .toEqual(['Sources', 'Phones', 'Accessories', 'Search test', 'API']);

    await fireEvent.click(screen.getByText('Create pipeline'));
    await flush();
    expect(create).toHaveBeenCalledWith(expect.objectContaining({
      slug: 'mobile-store',
      sources: [expect.objectContaining({ index_id: 'phones', position: 0 }),
                expect.objectContaining({ index_id: 'acc', position: 1 })],
    }));
    expect(savedIds).toEqual(['n1']);
  });

  it('shows why a pipeline cannot be saved', async () => {
    pipelinesStore.startNew();
    render(PipelineEditor, { indexes });
    await fireEvent.click(screen.getByText('Create pipeline'));
    expect(screen.getByRole('alert').textContent).toContain('Name is required');
  });

  it('configures a source tab with a live card preview', async () => {
    vi.spyOn(pipelineRepository, 'get').mockResolvedValue(saved);
    await pipelinesStore.open('p1');
    render(PipelineEditor, { indexes });
    expect((screen.getByText('Save pipeline') as HTMLButtonElement).disabled).toBe(true);

    await fireEvent.click(screen.getByRole('tab', { name: 'Phones' }));
    await flush();
    expect(screen.getAllByText('Aurora X').length).toBeGreaterThan(0);   // mapped title in the preview

    const filter = screen.getByPlaceholderText(/in_stock:=true/);
    await fireEvent.input(filter, { target: { value: 'colour:=red' } });
    expect(screen.getByText('This source cannot filter on colour.')).toBeTruthy();
    await fireEvent.input(filter, { target: { value: 'colour=red' } });
    expect(filter.getAttribute('aria-invalid')).toBe('true');
    expect(screen.getByText('Unsaved changes')).toBeTruthy();
    expect((screen.getByText('Save pipeline') as HTMLButtonElement).disabled).toBe(false);
  });

  it('search test shows each tab with its count and errors', async () => {
    vi.spyOn(pipelineRepository, 'get').mockResolvedValue(saved);
    const search = vi.spyOn(pipelineRepository, 'search').mockResolvedValue({
      active_tab: 'all', found: 3, page: 1, facet_counts: [],
      tabs: [{ key: 'all', label: 'All', found: 3, error: null },
             { key: 'phones', label: 'Phones', found: 3, error: null },
             { key: 'acc', label: 'Accessories', found: 0, error: 'timeout' }],
      hits: [{ document: {}, _source: 'phones', _card: { title: 'Aurora X', price: 799 } }],
    });
    await pipelinesStore.open('p1');
    render(PipelineEditor, { indexes });
    await fireEvent.click(screen.getByRole('tab', { name: 'Search test' }));
    await fireEvent.input(screen.getByLabelText('Test query'), { target: { value: 'aurora' } });
    await fireEvent.click(screen.getByText('Search all tabs'));
    await flush();
    expect(search).toHaveBeenCalledWith('mobile-store', expect.objectContaining({ q: 'aurora', tab: null }));
    expect(screen.getByText('Aurora X')).toBeTruthy();
    expect(screen.getByText(/Accessories: timed out/)).toBeTruthy();
  });

  it('deletes after confirmation', async () => {
    vi.spyOn(pipelineRepository, 'get').mockResolvedValue(saved);
    const remove = vi.spyOn(pipelineRepository, 'remove').mockResolvedValue(undefined);
    await pipelinesStore.open('p1');
    const { component } = render(PipelineEditor, { indexes });
    const deleted = vi.fn();
    component.$on('deleted', deleted);
    await fireEvent.click(screen.getByText('Delete'));
    expect(remove).not.toHaveBeenCalled();
    await fireEvent.click(screen.getByText('Yes, delete'));
    await flush();
    expect(remove).toHaveBeenCalledWith('p1');
    expect(deleted).toHaveBeenCalledOnce();
    expect(get(pipelinesStore).draft).toBeNull();
  });
});
