// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { get } from 'svelte/store';
import { config } from '../../src/lib/stores/builderStore';
import { editCustomCss, compileNow, cssStatus, cssProblems } from '../../src/lib/controller/customCssController';

function reply(status: number, body: unknown) {
  return vi.fn().mockResolvedValue({ ok: status < 300, status, json: async () => body });
}

describe('customCssController', () => {
  beforeEach(() => { vi.useFakeTimers(); config.update(c => ({ ...c, custom_css: null })); });
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

  it('puts backend-compiled CSS on the draft after a pause', async () => {
    const fetch = reply(200, { compiled: '.isp-page .a { color: red; }', hash: 'h1' });
    vi.stubGlobal('fetch', fetch);
    editCustomCss({ source: '.a { color: red }' });
    expect(fetch).not.toHaveBeenCalled();
    await vi.runAllTimersAsync();
    expect(fetch).toHaveBeenCalledOnce();
    expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ source: '.a { color: red }', lang: 'css', owner: 'page' });
    expect(get(config).custom_css).toMatchObject({ source: '.a { color: red }', compiled: '.isp-page .a { color: red; }', hash: 'h1' });
    expect(get(cssStatus)).toBe('ok');
  });

  it('shows line problems and keeps the last good CSS', async () => {
    config.update(c => ({ ...c, custom_css: { lang: 'css', source: 'x', compiled: 'GOOD', hash: 'g' } }));
    vi.stubGlobal('fetch', reply(422, { detail: { message: 'm', problems: [{ line: 2, column: 4, message: 'bad url' }] } }));
    editCustomCss({ source: '.a{}\n.b{background:url(https://x)}' });
    await vi.runAllTimersAsync();
    expect(get(cssStatus)).toBe('error');
    expect(get(cssProblems)).toEqual([{ line: 2, column: 4, message: 'bad url' }]);
    expect(get(config).custom_css?.compiled).toBe('GOOD');
  });

  it('clears compiled CSS when the source is emptied, without calling the backend', async () => {
    const fetch = reply(200, {});
    vi.stubGlobal('fetch', fetch);
    config.update(c => ({ ...c, custom_css: { lang: 'css', source: '', compiled: 'OLD', hash: 'o' } }));
    await compileNow();
    expect(fetch).not.toHaveBeenCalled();
    expect(get(config).custom_css?.compiled).toBe('');
  });
});
