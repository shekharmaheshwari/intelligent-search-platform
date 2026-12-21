// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Builder preview route: renders the real published page from a draft config
 * sent by postMessage, and updates it live.
 */
import { test, expect } from '@playwright/test';
import { VARIANT_PAGES } from './fixtures/variants.mjs';
import { STYLE_PAGES } from './fixtures/pages.mjs';

test.beforeEach(({}, info) => test.skip(info.project.name !== 'desktop', 'one width is enough'));

async function post(page: import('@playwright/test').Page, config: unknown) {
  // At top level window.parent is the window itself, which the preview accepts as its parent.
  await page.evaluate(c => window.postMessage({ type: 'isp-preview-config', config: c }, window.location.origin), config);
}

test('draws the draft page and updates it live', async ({ page }) => {
  await page.route(url => !['127.0.0.1', 'localhost'].includes(url.hostname), r => r.abort());
  await page.goto('/preview');
  await expect(page.getByText('Choose an index or pipeline')).toBeVisible();

  const garden = VARIANT_PAGES.garden as any;
  await post(page, garden);
  await expect(page.locator('.isp-hero__title')).toHaveText('Grow something good');
  await expect(page.locator('.card').first()).toBeVisible();

  // a text edit updates in place (no new search)
  const hero = garden.layout.sections.find((s: any) => s.id === 'hero');
  const edited = { ...garden, layout: { ...garden.layout, sections: garden.layout.sections.map((s: any) =>
    s === hero ? { ...s, content: { ...s.content, title: 'Edited title' } } : s) } };
  await post(page, edited);
  await expect(page.locator('.isp-hero__title')).toHaveText('Edited title');

  // compiled custom CSS from the draft is applied
  await post(page, { ...edited, custom_css: (STYLE_PAGES['custom-css'] as any).custom_css });
  await expect.poll(() => page.locator('.isp-card__title').first().evaluate(e => getComputedStyle(e).color)).toBe('rgb(7, 8, 9)');
});

test('ignores messages of other types', async ({ page }) => {
  await page.goto('/preview');
  await page.evaluate(() => window.postMessage({ type: 'something-else', config: { index_id: 'x' } }, window.location.origin));
  await expect(page.getByText('Choose an index or pipeline')).toBeVisible();
});
