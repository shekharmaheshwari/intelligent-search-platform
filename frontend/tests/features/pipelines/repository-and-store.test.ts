// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { get } from 'svelte/store';
import { ApiError } from '../../../src/lib/http';
import { pipelineRepository } from '../../../src/features/pipelines/PipelineRepository';
import { pipelinesStore } from '../../../src/features/pipelines/pipelines-store';
import { addSource, setName } from '../../../src/features/pipelines/draft';
import { DEFAULT_SETTINGS, type PipelineRecord } from '../../../src/features/pipelines/types';

const rec = (over: Partial<PipelineRecord> = {}): PipelineRecord => ({
  id: 'p1', version: 'v1', name: 'Store', slug: 'store', description: '',
  settings: { ...DEFAULT_SETTINGS }, sources: [], ...over,
});

function respond(status: number, body: unknown) {
  return new Response(body === undefined ? null : JSON.stringify(body), { status });
}

beforeEach(() => pipelinesStore.reset());
afterEach(() => vi.restoreAllMocks());

describe('PipelineRepository', () => {
  it('calls the pipeline endpoints', async () => {
    const fetch = vi.spyOn(globalThis, 'fetch').mockImplementation(async () => respond(200, rec()));
    await pipelineRepository.get('my store');
    await pipelineRepository.update('p1', rec());
    await pipelineRepository.search('store', { q: 'x', tab: 'all' });
    const calls = fetch.mock.calls.map(([url, opts]) => [String(url).replace(/^.*\/v1/, ''), opts?.method ?? 'GET']);
    expect(calls).toEqual([
      ['/pipelines/my%20store', 'GET'],
      ['/pipelines/p1', 'PUT'],
      ['/pipelines/store/search/public', 'POST'],
    ]);
  });

  it('turns error bodies into readable messages', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(respond(422, { detail: { errors: ['Name is required'] } }));
    const err = await pipelineRepository.create(rec()).catch(e => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(422);
    expect(err.messages).toEqual(['Name is required']);
  });

  it('treats a source without filterable fields as having none', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(respond(400, { detail: 'external' }));
    expect(await pipelineRepository.filterableFields('ext')).toEqual([]);
  });
});

describe('pipelinesStore', () => {
  it('opens a pipeline into a clean draft', async () => {
    vi.spyOn(pipelineRepository, 'get').mockResolvedValue(rec({ id: 'p1', slug: 'store' }));
    await pipelinesStore.open('store');
    const s = get(pipelinesStore);
    expect(s.openId).toBe('p1');
    expect(s.draft?.name).toBe('Store');
    expect(s.loading).toBe(false);
  });

  it('creates a new pipeline and adds it to the list', async () => {
    const create = vi.spyOn(pipelineRepository, 'create').mockResolvedValue(rec({ id: 'new1', name: 'Mobile' }));
    pipelinesStore.startNew();
    pipelinesStore.edit(d => addSource(setName(d, 'Mobile'), { id: 'phones', name: 'Phones' }));
    const saved = await pipelinesStore.save();
    expect(create).toHaveBeenCalledWith(expect.objectContaining({ name: 'Mobile', slug: 'mobile' }));
    expect(saved?.id).toBe('new1');
    expect(get(pipelinesStore).list.map(p => p.id)).toEqual(['new1']);
    expect(get(pipelinesStore).openId).toBe('new1');
  });

  it('shows draft problems without calling the API', async () => {
    const create = vi.spyOn(pipelineRepository, 'create');
    pipelinesStore.startNew();
    expect(await pipelinesStore.save()).toBeNull();
    expect(create).not.toHaveBeenCalled();
    expect(get(pipelinesStore).errors).toContain('Name is required');
  });

  it('shows the backend validation errors', async () => {
    vi.spyOn(pipelineRepository, 'get').mockResolvedValue(rec());
    vi.spyOn(pipelineRepository, 'update').mockRejectedValue(
      new ApiError(422, { detail: { errors: ['Phones: cannot filter on colour'] } }, ''));
    await pipelinesStore.open('p1');
    pipelinesStore.edit(d => setName(d, 'Renamed'));
    expect(await pipelinesStore.save()).toBeNull();
    const s = get(pipelinesStore);
    expect(s.errors).toEqual(['Phones: cannot filter on colour']);
    expect(s.saving).toBe(false);
    expect(s.draft?.name).toBe('Renamed');   // edits kept
  });

  it('ignores a slow response for a pipeline the admin has already left', async () => {
    let finish!: (r: PipelineRecord) => void;
    vi.spyOn(pipelineRepository, 'get').mockImplementation(() => new Promise(r => { finish = r; }));
    const opening = pipelinesStore.open('old');
    pipelinesStore.startNew();
    finish(rec({ id: 'old', name: 'Old' }));
    await opening;
    expect(get(pipelinesStore).draft?.name).toBe('');
  });

  it('a save that finishes after switching pipelines leaves the new one alone', async () => {
    let finish!: (r: PipelineRecord) => void;
    vi.spyOn(pipelineRepository, 'get').mockImplementation(async ref => rec({ id: ref, name: ref }));
    vi.spyOn(pipelineRepository, 'update').mockImplementation(() => new Promise(r => { finish = r; }));
    await pipelinesStore.open('a');
    pipelinesStore.edit(d => setName(d, 'A renamed'));
    const saving = pipelinesStore.save();
    await pipelinesStore.open('b');
    pipelinesStore.edit(d => setName(d, 'B edited'));
    finish(rec({ id: 'a', name: 'A renamed' }));
    expect(await saving).toBeNull();
    const s = get(pipelinesStore);
    expect(s.openId).toBe('b');
    expect(s.draft?.name).toBe('B edited');
    expect(s.list.find(p => p.id === 'a')?.name).toBe('A renamed');   // sidebar still updated
  });

  it('edits made while saving are kept and stay unsaved', async () => {
    let finish!: (r: PipelineRecord) => void;
    vi.spyOn(pipelineRepository, 'get').mockResolvedValue(rec());
    vi.spyOn(pipelineRepository, 'update').mockImplementation(() => new Promise(r => { finish = r; }));
    await pipelinesStore.open('p1');
    pipelinesStore.edit(d => setName(d, 'First'));
    const saving = pipelinesStore.save();
    pipelinesStore.edit(d => setName(d, 'Second'));
    finish(rec({ name: 'First', version: 'v2' }));
    await saving;
    const s = get(pipelinesStore);
    expect(s.saved?.name).toBe('First');
    expect(s.draft?.name).toBe('Second');
    expect(s.saving).toBe(false);
  });

  it('a new pipeline started while another is loading is not stuck loading', async () => {
    let finish!: (r: PipelineRecord) => void;
    vi.spyOn(pipelineRepository, 'get').mockImplementation(() => new Promise(r => { finish = r; }));
    const opening = pipelinesStore.open('slow');
    pipelinesStore.startNew();
    expect(get(pipelinesStore).loading).toBe(false);
    finish(rec({ id: 'slow' }));
    await opening;
    const s = get(pipelinesStore);
    expect(s.loading).toBe(false);
    expect(s.openId).toBeNull();
    expect(s.draft?.name).toBe('');
  });

  it('a failed open that was abandoned shows no error', async () => {
    let fail!: (e: Error) => void;
    vi.spyOn(pipelineRepository, 'get').mockImplementation(() => new Promise((_, r) => { fail = r; }));
    const opening = pipelinesStore.open('gone');
    pipelinesStore.close();
    fail(new Error('404'));
    await opening;
    expect(get(pipelinesStore).errors).toEqual([]);
  });

  it('deletes and drops it from the list', async () => {
    vi.spyOn(pipelineRepository, 'list').mockResolvedValue([rec(), rec({ id: 'p2' })]);
    vi.spyOn(pipelineRepository, 'get').mockResolvedValue(rec());
    const remove = vi.spyOn(pipelineRepository, 'remove').mockResolvedValue(undefined);
    await pipelinesStore.loadList();
    await pipelinesStore.open('p1');
    expect(await pipelinesStore.remove()).toBe(true);
    expect(remove).toHaveBeenCalledWith('p1');
    const s = get(pipelinesStore);
    expect(s.list.map(p => p.id)).toEqual(['p2']);
    expect(s.draft).toBeNull();
  });
});
