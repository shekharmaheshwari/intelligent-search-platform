// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { get } from 'svelte/store';
import { config } from '../../src/lib/stores/builderStore';
import { defaultPageConfig } from '../../src/lib/types';
import { pdpCss } from '../../src/lib/pdp/pdpCssController';
import { pageStyleTags } from '../../src/lib/styles/pageStyleTags';

const css = (compiled: string) => ({ lang: 'css' as const, source: 'x', compiled, hash: 'h' });

describe('product page CSS', () => {
  beforeEach(() => { vi.useFakeTimers(); config.set({ ...defaultPageConfig(), index_id: 'idx1', custom_css: null, pdp: null }); });
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

  it('compiles into the design being edited, not the page CSS', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({ compiled: '.isp-page .pdp-row{gap:4px}', hash: 'p1' }) }));
    pdpCss.edit({ source: '.pdp-row { gap: 4px }' });
    await vi.runAllTimersAsync();
    expect(get(config).pdp?.custom_css).toMatchObject({ source: '.pdp-row { gap: 4px }', compiled: '.isp-page .pdp-row{gap:4px}', hash: 'p1' });
    expect(get(config).custom_css).toBeNull();
    expect(get(pdpCss.status)).toBe('ok');
  });

  it('puts the product page CSS after the page CSS', () => {
    const tags = pageStyleTags({ ...defaultPageConfig(), custom_css: css('PAGE') }, css('PDP'));
    expect(tags.indexOf('PAGE')).toBeGreaterThan(-1);
    expect(tags.indexOf('PDP')).toBeGreaterThan(tags.indexOf('PAGE'));
    expect(tags).toContain('data-isp-css="pdp"');
  });

  it('adds no product page tag when there is none', () => {
    expect(pageStyleTags(defaultPageConfig(), null)).not.toContain('data-isp-css="pdp"');
  });
});
