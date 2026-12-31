// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { get } from 'svelte/store';
import { serverFeatures } from '../../src/lib/features/serverFeatures';
import { features, loadFeatures, resetFeatures } from '../../src/lib/features/featureStore';

const reply = (status: number, body: unknown) =>
  vi.fn().mockResolvedValue({ ok: status < 400, status, json: async () => body }) as unknown as typeof fetch;

describe('serverFeatures', () => {
  it('is on only when ISP clearly says so', async () => {
    expect(await serverFeatures('http://isp', 100, reply(200, { commerce: true }))).toEqual({ commerce: true });
    expect(await serverFeatures('http://isp', 100, reply(200, { commerce: false }))).toEqual({ commerce: false });
    expect(await serverFeatures('http://isp', 100, reply(200, { commerce: 'yes' }))).toEqual({ commerce: false });
    expect(await serverFeatures('http://isp', 100, reply(200, null))).toEqual({ commerce: false });
  });

  it('is off when ISP is down, errors or is too slow', async () => {
    expect(await serverFeatures('http://isp', 100, reply(404, {}))).toEqual({ commerce: false });
    expect(await serverFeatures('http://isp', 100, vi.fn().mockRejectedValue(new Error('down')) as unknown as typeof fetch)).toEqual({ commerce: false });
    const slow = ((_: string, init: RequestInit) => new Promise((_r, reject) =>
      init.signal?.addEventListener('abort', () => reject(new Error('timeout'))))) as unknown as typeof fetch;
    expect(await serverFeatures('http://isp', 20, slow)).toEqual({ commerce: false });
  });

  it('asks the features endpoint', async () => {
    const f = reply(200, { commerce: true });
    await serverFeatures('http://isp:8001', 100, f);
    expect((f as unknown as ReturnType<typeof vi.fn>).mock.calls[0][0]).toBe('http://isp:8001/v1/features');
  });
});

describe('feature store (builder)', () => {
  beforeEach(() => resetFeatures());

  it('starts off and loads once', async () => {
    expect(get(features).commerce).toBe(false);
    const f = reply(200, { commerce: true });
    await Promise.all([loadFeatures(f), loadFeatures(f)]);
    expect(get(features).commerce).toBe(true);
    expect((f as unknown as ReturnType<typeof vi.fn>).mock.calls).toHaveLength(1);
  });

  it('stays off when ISP can’t be asked', async () => {
    await loadFeatures(vi.fn().mockRejectedValue(new Error('down')) as unknown as typeof fetch);
    expect(get(features).commerce).toBe(false);
  });
});
