// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Visual baseline of published pages at desktop, tablet and mobile widths
 * (projects in playwright.config.ts). The section/region refactor must keep
 * these identical — see docs/style.md §8.
 */
import { test, expect } from '@playwright/test';
import { PAGES } from './fixtures/pages.mjs';
import { openPage, settle } from './support';

for (const id of Object.keys(PAGES)) {
  test(`page ${id}`, async ({ page }) => {
    await openPage(page, id);
    await expect(page).toHaveScreenshot(`${id}.png`, { fullPage: true });
  });
}

test('page with a search and a facet selected', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'facets sit in a drawer below desktop; covered by the functional tests');
  await openPage(page, 'basic', '?q=planter');
  await page.locator('.facet-opt', { hasText: 'Fern & Co' }).first().click();
  await expect(page.locator('.card').first()).toBeVisible();
  await settle(page);
  await expect(page).toHaveScreenshot('basic-filtered.png', { fullPage: true });
});

test('chat panel open', async ({ page }) => {
  await openPage(page, 'chat');
  await page.locator('.chat-fab').click();
  await expect(page.locator('.chat-panel')).toBeVisible();
  await expect(page).toHaveScreenshot('chat-open.png');
});
