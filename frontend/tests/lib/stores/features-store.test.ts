import { describe, it, expect, vi, beforeEach } from 'vitest';
import { get } from 'svelte/store';
import { buildAllowsCommerce, featuresStore, loadFeatures, resetFeatures, visibleFeatures } from '../../../src/lib/stores/features-store';

const reply = (body: unknown, ok = true) => vi.fn().mockResolvedValue({ ok, json: async () => body }) as unknown as typeof fetch;

describe('console features', () => {
  beforeEach(() => resetFeatures());

  it('ISP decides; the build can only hide', () => {
    expect(visibleFeatures({ commerce: true }, undefined).commerce).toBe(true);
    expect(visibleFeatures({ commerce: true }, 'true').commerce).toBe(true);
    expect(visibleFeatures({ commerce: true }, 'false').commerce).toBe(false);
    expect(visibleFeatures({ commerce: false }, 'true').commerce).toBe(false);
    expect(visibleFeatures(null, 'true').commerce).toBe(false);
    expect(buildAllowsCommerce('FALSE')).toBe(false);
  });

  it('is off while loading and on once ISP says so', async () => {
    expect(get(featuresStore).commerce).toBe(false);
    await loadFeatures(reply({ commerce: true }), undefined);
    expect(get(featuresStore).commerce).toBe(true);
  });

  it('stays off when ISP fails or answers badly', async () => {
    await loadFeatures(vi.fn().mockRejectedValue(new Error('down')) as unknown as typeof fetch, undefined);
    expect(get(featuresStore).commerce).toBe(false);
    resetFeatures();
    await loadFeatures(reply({}, false), undefined);
    expect(get(featuresStore).commerce).toBe(false);
  });

  it('does not even ask ISP when the build hides commerce', async () => {
    const f = reply({ commerce: true });
    await loadFeatures(f, 'false');
    expect(f).not.toHaveBeenCalled();
    expect(get(featuresStore).commerce).toBe(false);
  });
});
