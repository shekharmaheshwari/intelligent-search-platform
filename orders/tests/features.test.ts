import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/svelte';
import { commerceOn } from '../src/lib/features';
import OrdersPage from '../src/components/OrdersPage.svelte';

const reply = (body: unknown, ok = true) => vi.fn().mockResolvedValue({ ok, json: async () => body }) as unknown as typeof fetch;

describe('commerceOn', () => {
  it('is on only when ISP clearly says so', async () => {
    expect(await commerceOn(reply({ commerce: true }))).toBe(true);
    expect(await commerceOn(reply({ commerce: false }))).toBe(false);
    expect(await commerceOn(reply({ commerce: true }, false))).toBe(false);
    expect(await commerceOn(vi.fn().mockRejectedValue(new Error('down')) as unknown as typeof fetch)).toBe(false);
  });
});

describe('Orders app with commerce off', () => {
  it('says so and asks ISP for nothing else', async () => {
    const f = vi.spyOn(globalThis, 'fetch').mockResolvedValue({ ok: true, json: async () => ({ commerce: false }) } as Response);
    render(OrdersPage);
    expect(await screen.findByText(/Commerce is turned off/)).toBeTruthy();
    expect(f).toHaveBeenCalledTimes(1);
    expect(String(f.mock.calls[0][0])).toMatch(/\/v1\/features$/);
    f.mockRestore();
  });
});
