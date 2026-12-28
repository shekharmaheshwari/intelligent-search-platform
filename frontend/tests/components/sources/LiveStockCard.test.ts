// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, fireEvent, screen } from '@testing-library/svelte';
import { tick } from 'svelte';

const get = vi.fn();
const save = vi.fn();
const test = vi.fn();
vi.mock('../../../src/lib/liveStockApi', () => ({
  liveStockApi: {
    get: (...a: unknown[]) => get(...a), save: (...a: unknown[]) => save(...a), test: (...a: unknown[]) => test(...a),
  },
}));

import LiveStockCard from '../../../src/components/sources/LiveStockCard.svelte';
import { buildLiveStockBody, initLiveStockForm, validateLiveStockForm } from '../../../src/components/sources/LiveStockCard.helpers';

const flush = () => new Promise(r => setTimeout(r, 0));
const SAVED = {
  source: 'rest', url: 'https://inv.test/items/{id}', method: 'GET', headers: {}, body: '',
  auth: { type: 'api_key', key_name: 'X-Key', key_value: '', key_value_saved: true },
  available_path: 'data.in_stock', quantity_path: 'data.qty', price_path: '', currency_path: '',
  timeout_s: 1.5, cache_s: 5, on_error: 'allow',
};

beforeEach(() => { vi.clearAllMocks(); get.mockResolvedValue(SAVED); save.mockImplementation(async (_i, b) => ({ ...SAVED, ...b, auth: SAVED.auth })); });

describe('live stock helpers', () => {
  it('keeps a saved secret left blank, and removes secrets when auth is None', () => {
    const f = initLiveStockForm(SAVED as any);
    expect(validateLiveStockForm(f)).toBe('');                       // saved key counts as set
    expect(buildLiveStockBody(f).auth.key_value).toBeNull();
    f.auth.type = 'none';
    expect(buildLiveStockBody(f).auth.key_value).toBe('');
  });

  it('needs a full URL and at least one response path', () => {
    const f = initLiveStockForm({ ...SAVED, url: 'inv.test' } as any);
    expect(validateLiveStockForm(f)).toMatch(/full URL/);
    const g = initLiveStockForm({ ...SAVED, available_path: '', quantity_path: '' } as any);
    expect(validateLiveStockForm(g)).toMatch(/response path/);
  });
});

describe('LiveStockCard', () => {
  it('loads the saved REST setup without showing the secret, and saves it', async () => {
    render(LiveStockCard, { indexId: 'idx1', connectorType: 'rest' });
    await flush();
    expect((screen.getByDisplayValue('https://inv.test/items/{id}'))).toBeTruthy();
    expect(screen.getByText(/saved key value is kept/)).toBeTruthy();
    expect(screen.queryByText('Shopify', { exact: false })).toBeNull();   // not a Shopify index
    await fireEvent.click(screen.getByText('Save live stock'));
    await flush();
    expect(save).toHaveBeenCalledOnce();
    expect(save.mock.calls[0][1]).toMatchObject({ source: 'rest', quantity_path: 'data.qty', auth: { key_value: null } });
    expect(screen.getByText('✓ Saved')).toBeTruthy();
  });

  it('fills the request from a pasted curl command', async () => {
    render(LiveStockCard, { indexId: 'idx1' });
    await flush();
    await fireEvent.input(screen.getByLabelText('Paste a curl command'),
      { target: { value: `curl -X POST 'https://stock.test/lookup' -d '{"sku": "{id}"}'` } });
    await tick();
    expect(screen.getByDisplayValue('https://stock.test/lookup')).toBeTruthy();
  });

  it('checks an item and shows what was read, or the error', async () => {
    test.mockResolvedValueOnce({ ok: true, result: { available: true, quantity: 2, price_cents: 1999, currency: 'USD', source: 'rest', elapsed_ms: 120 } });
    render(LiveStockCard, { indexId: 'idx1' });
    await flush();
    await fireEvent.input(screen.getByLabelText('Item id to test'), { target: { value: 'p1' } });
    await fireEvent.click(screen.getByText('Check now'));
    await flush();
    expect(test).toHaveBeenCalledWith('idx1', 'p1');
    expect(screen.getByText('120 ms')).toBeTruthy();
    expect(screen.getByText('Yes')).toBeTruthy();

    test.mockResolvedValueOnce({ ok: false, error: 'No answer within 1.5s' });
    await fireEvent.click(screen.getByText('Check now'));
    await flush();
    expect(screen.getByRole('alert').textContent).toBe('No answer within 1.5s');
  });

  it('offers Shopify only on Shopify indexes', async () => {
    get.mockResolvedValue({ ...SAVED, source: 'none' });
    render(LiveStockCard, { indexId: 'idx1', connectorType: 'shopify' });
    await flush();
    expect(screen.getByText('Shopify')).toBeTruthy();
    expect(screen.queryByText('Check now')).toBeNull();               // nothing to check with index fields
  });
});
