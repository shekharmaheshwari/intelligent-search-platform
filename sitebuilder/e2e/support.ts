// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import type { Page } from '@playwright/test';
import { expect } from '@playwright/test';

/**
 * Open a published fixture page and wait until results are on screen.
 * Requests that leave the machine (e.g. Google Fonts) are blocked so every run
 * renders the same; system fonts are used instead.
 */
export async function openPage(page: Page, id: string, query = ''): Promise<void> {
  await page.route(url => !['127.0.0.1', 'localhost'].includes(url.hostname), route => route.abort());
  await page.goto(`/p/${id}${query}`);
  await expect(page.locator('.card').first()).toBeVisible();
  await settle(page);
}

/** Wait for images and fonts, so a screenshot never catches half-loaded tiles. */
export async function settle(page: Page): Promise<void> {
  await page.waitForLoadState('networkidle');
  await page.evaluate(async () => {
    await document.fonts.ready;
    // Lazy images below the fold never load on their own; full-page shots need them all.
    for (const img of document.images) img.loading = 'eager';
    await Promise.all([...document.images].map(img => img.complete ? null : new Promise(r => { img.onload = img.onerror = r; })));
  });
}
