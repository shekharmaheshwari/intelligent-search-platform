// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Published sites (docs/style.md §6): routes, shared sections, site look and CSS, search destination. */
import { test, expect } from '@playwright/test';

test.beforeEach(async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'one width is enough');
  await page.route(url => !['127.0.0.1', 'localhost'].includes(url.hostname), r => r.abort());
});

test('the site root is its home page, with shared sections and site CSS', async ({ page }) => {
  await page.goto('/s/garden');
  await expect(page).toHaveTitle('Home · Garden Site');
  await expect(page.locator('.isp-hero__title')).toHaveText('A garden shop');
  await expect(page.getByText('Site-wide notice')).toBeVisible();
  await expect(page.locator('.isp-footer, footer').getByText('Garden Site footer')).toBeVisible();
  // content page: no search ran, no results
  await expect(page.locator('.isp-results, .result-range')).toHaveCount(0);
  // site look and site CSS (isp-site layer)
  expect(await page.locator('.isp-page').evaluate(e => getComputedStyle(e).getPropertyValue('--accent').trim())).toBe('#2f6b3a');
  expect(await page.locator('.isp-header__logo').evaluate(e => getComputedStyle(e).color)).toBe('rgb(9, 9, 9)');
  expect(await page.locator('style[data-isp-css="site"]').textContent()).toContain('@layer isp-site');
});

test('a page can hide a shared section', async ({ page }) => {
  await page.goto('/s/garden/about');
  await expect(page.locator('.isp-hero__title')).toHaveText('About us');
  await expect(page.getByText('Site-wide notice')).toHaveCount(0);
  await expect(page.locator('.isp-header')).toBeVisible();
});

const hydrated = (page: import('@playwright/test').Page) =>
  page.locator('astro-island:not([ssr])').first().waitFor({ state: 'attached' });

test('header search on a content page goes to the site search page', async ({ page }) => {
  await page.goto('/s/garden/about');
  await hydrated(page);
  await page.locator('.isp-header__search input').fill('planter');
  await page.locator('.isp-header__search input').press('Enter');
  await expect(page).toHaveURL(/\/s\/garden\/shop\?q=planter$/);
  await expect(page.locator('.result-range')).toContainText('for “planter”');
  await expect(page.locator('.card').first()).toBeVisible();
});

test('the search page searches in place', async ({ page }) => {
  await page.goto('/s/garden/shop');
  await expect(page.locator('.card').first()).toBeVisible();
  await page.locator('.isp-header__search input').fill('planter');
  await page.locator('.isp-header__search input').press('Enter');
  await expect(page).toHaveURL(/\/s\/garden\/shop\?q=planter$/);
});

test('unknown pages 404; unchanged pages revalidate with 304', async ({ page, request }) => {
  expect((await page.goto('/s/garden/nope'))!.status()).toBe(404);
  const first = await request.get('/s/garden/shop');
  const etag = first.headers()['etag'];
  expect(etag).toBeTruthy();
  const again = await request.get('/s/garden/shop', { headers: { 'If-None-Match': etag } });
  expect(again.status()).toBe(304);
});

test.describe('without JavaScript', () => {
  test.use({ javaScriptEnabled: false });
  test('header search still goes to the site search page', async ({ page }) => {
    await page.goto('/s/garden/about');
    await page.locator('.isp-header__search input').fill('planter');
    await page.locator('.isp-header__search input').press('Enter');
    await expect(page).toHaveURL(/\/s\/garden\/shop\?q=planter$/);
  });
});
