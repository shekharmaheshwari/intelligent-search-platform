// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Applied theme packages on published pages (docs/style.md §2.4, §4.5). */
import { test, expect } from '@playwright/test';
import { openPage } from './support';
import { STYLE_PAGES } from './fixtures/pages.mjs';

test.beforeEach(({}, info) => test.skip(info.project.name !== 'desktop', 'one width is enough'));

const color = (page: import('@playwright/test').Page, sel: string) =>
  page.locator(sel).first().evaluate(e => getComputedStyle(e).color);

test('theme CSS is in isp-theme, below the page CSS', async ({ page }) => {
  await openPage(page, 'themed');
  expect(await color(page, '.isp-card__title')).toBe('rgb(3, 3, 3)');    // page beats theme
  expect(await color(page, '.isp-card__price')).toBe('rgb(2, 2, 2)');    // theme beats built-in
  const order = await page.locator('style[data-isp-theme], style[data-isp-css]')
    .evaluateAll(els => els.map(e => e.getAttribute('data-isp-css') ?? 'vars'));
  expect(order).toEqual(['vars', 'theme', 'page']);
});

test('sample sections from a theme are not published', async ({ page }) => {
  await openPage(page, 'themed');
  await expect(page.locator('.isp-header')).toBeVisible();
  await expect(page.getByText('Sample announcement')).toHaveCount(0);
});

test('…but the builder preview shows them', async ({ page }) => {
  await page.route(url => !['127.0.0.1', 'localhost'].includes(url.hostname), r => r.abort());
  await page.goto('/preview');
  await expect(page.getByText('Choose an index or pipeline')).toBeVisible();   // listening
  await page.evaluate(c => window.postMessage({ type: 'isp-preview-config', config: c }, window.location.origin),
                      STYLE_PAGES.themed as any);
  await expect(page.getByText('Sample announcement')).toBeVisible();
  await expect(page.locator('[data-placeholder="true"]')).toHaveCount(1);
});
