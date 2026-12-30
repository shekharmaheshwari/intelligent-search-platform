// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, fireEvent, screen } from '@testing-library/svelte';
import { pdpRepository } from '../../../src/features/pdp/PdpRepository';
import type { PdpState } from '../../../src/features/pdp/types';
import PdpTab from '../../../src/features/pdp/components/PdpTab.svelte';
import PdpFieldTable from '../../../src/features/pdp/components/PdpFieldTable.svelte';
import PdpResponsePreview from '../../../src/features/pdp/components/PdpResponsePreview.svelte';

const flush = () => new Promise(r => setTimeout(r, 0));

const state: PdpState = {
  enabled: true,
  sample_id: 'gp-1',
  fields: [
    { name: 'title', label: 'Name', enabled: true, type: 'text', sample: 'Blue planter', missing: false },
    { name: 'supplier_cost', label: 'Cost', enabled: false, type: 'number', sample: '11.2', missing: false },
    { name: 'old', label: 'Old', enabled: true, type: '', sample: '', missing: true },
  ],
};

beforeEach(() => {
  vi.spyOn(pdpRepository, 'getConfig').mockResolvedValue(structuredClone(state));
  vi.spyOn(pdpRepository, 'getProduct').mockResolvedValue({
    index_id: 'abc', product: { id: 'gp-1', title: 'Blue planter' }, labels: { title: 'Name' },
  });
});
afterEach(() => vi.restoreAllMocks());

describe('PdpFieldTable', () => {
  it('shows each field with its toggle, label, sample and a flag for fields gone from documents', () => {
    render(PdpFieldTable, { rows: state.fields });
    expect(screen.getByText('Fields · 2 of 3 returned')).toBeTruthy();
    expect((screen.getByLabelText('Return title') as HTMLInputElement).checked).toBe(true);
    expect((screen.getByLabelText('Label for supplier_cost') as HTMLInputElement).value).toBe('Cost');
    expect(screen.getByText('Blue planter')).toBeTruthy();
    expect(screen.getByText('not in documents')).toBeTruthy();
  });

  it('filters fields and says when nothing matches', async () => {
    render(PdpFieldTable, { rows: state.fields });
    await fireEvent.input(screen.getByLabelText('Find a field'), { target: { value: 'cost' } });
    expect(screen.queryByLabelText('Return title')).toBeNull();
    expect(screen.getByLabelText('Return supplier_cost')).toBeTruthy();
    await fireEvent.input(screen.getByLabelText('Find a field'), { target: { value: 'zzz' } });
    expect(screen.getByText(/No field matches/)).toBeTruthy();
  });

  it('explains an empty index', () => {
    render(PdpFieldTable, { rows: [] });
    expect(screen.getByText(/No fields yet/)).toBeTruthy();
  });
});

describe('PdpTab', () => {
  it('loads the config and previews the public response for a sample document', async () => {
    render(PdpTab, { indexId: 'abc' });
    await flush(); await flush();
    expect(pdpRepository.getConfig).toHaveBeenCalledWith('abc');
    expect(pdpRepository.getProduct).toHaveBeenCalledWith('abc', 'gp-1');
    expect(screen.getByText(/"title": "Blue planter"/)).toBeTruthy();
    expect((screen.getByRole('button', { name: 'Save PDP settings' }) as HTMLButtonElement).disabled).toBe(true);
  });

  it('saves the toggled fields and refreshes the preview', async () => {
    const save = vi.spyOn(pdpRepository, 'saveConfig').mockImplementation(async (_id, body) => ({
      ...state, enabled: body.enabled,
      fields: state.fields.map((f, i) => ({ ...f, enabled: body.fields[i].enabled })),
    }));
    render(PdpTab, { indexId: 'abc' });
    await flush(); await flush();
    await fireEvent.click(screen.getByLabelText('Return supplier_cost'));
    const button = screen.getByRole('button', { name: 'Save PDP settings' }) as HTMLButtonElement;
    expect(button.disabled).toBe(false);
    await fireEvent.click(button);
    await flush(); await flush();
    expect(save).toHaveBeenCalledWith('abc', {
      enabled: true,
      fields: [
        { name: 'title', label: 'Name', enabled: true },
        { name: 'supplier_cost', label: 'Cost', enabled: true },
        { name: 'old', label: 'Old', enabled: true },
      ],
    });
    expect(screen.getByText('Saved')).toBeTruthy();
    expect(pdpRepository.getProduct).toHaveBeenCalledTimes(2);
  });

  it('asks to enable the API before previewing', async () => {
    vi.mocked(pdpRepository.getConfig).mockResolvedValue({ ...structuredClone(state), enabled: false });
    render(PdpTab, { indexId: 'abc' });
    await flush(); await flush();
    expect(pdpRepository.getProduct).not.toHaveBeenCalled();
    expect(screen.getByText(/Turn on the product page API and save/)).toBeTruthy();
  });

  it('shows the server message when loading fails', async () => {
    vi.mocked(pdpRepository.getConfig).mockRejectedValue(new Error('boom'));
    render(PdpTab, { indexId: 'abc' });
    await flush(); await flush();
    expect(screen.getByRole('alert').textContent).toContain('Something went wrong');
  });
});

describe('PdpResponsePreview', () => {
  function deferred<T>() {
    let resolve!: (v: T) => void;
    let reject!: (e: unknown) => void;
    const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej; });
    return { promise, resolve, reject };
  }
  const reply = (id: string) => ({ index_id: 'abc', product: { id, title: `Product ${id}` }, labels: {} });

  it('keeps the newest selection when an older request finishes last', async () => {
    const first = deferred<ReturnType<typeof reply>>();
    const second = deferred<ReturnType<typeof reply>>();
    vi.mocked(pdpRepository.getProduct)
      .mockReturnValueOnce(first.promise)
      .mockReturnValueOnce(second.promise);
    render(PdpResponsePreview, { indexId: 'abc', docId: 'old', enabled: true });
    await fireEvent.input(screen.getByLabelText('Document id'), { target: { value: 'new' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Show' }));
    expect(pdpRepository.getProduct).toHaveBeenLastCalledWith('abc', 'new');

    second.resolve(reply('new'));
    await flush();
    first.resolve(reply('old'));
    await flush();
    expect(screen.getByText(/Product new/)).toBeTruthy();
    expect(screen.queryByText(/Product old/)).toBeNull();
  });

  it('ignores an older failure that arrives after a newer success', async () => {
    const first = deferred<ReturnType<typeof reply>>();
    vi.mocked(pdpRepository.getProduct)
      .mockReturnValueOnce(first.promise)
      .mockResolvedValueOnce(reply('gp-1'));
    const { component } = render(PdpResponsePreview, { indexId: 'abc', docId: 'gp-1', enabled: true, version: 0 });
    component.$set({ version: 1 });                     // refreshed after a save
    await flush();
    first.reject(new Error('slow and failed'));
    await flush();
    expect(screen.getByText(/Product gp-1/)).toBeTruthy();
    expect(screen.queryByText(/No product with that id/)).toBeNull();
  });
});
