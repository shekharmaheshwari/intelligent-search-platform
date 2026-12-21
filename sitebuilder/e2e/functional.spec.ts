// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Behaviour of published pages that the layout refactor must keep: filters,
 * price filter, sort, pagination, URL sync, suggestions, chat, pipeline tabs,
 * quick view and the mobile filter drawer. Runs against the mock ISP.
 */
import { test, expect, type Page } from '@playwright/test';
import { openPage } from './support';

const cards  = (page: Page) => page.locator('.card');
const titles = (page: Page) => page.locator('.card').evaluateAll(els => els.map(e => e.querySelector('.card-title')?.textContent?.trim() ?? ''));
const range  = (page: Page) => page.locator('.result-range');
const prices = (page: Page) => page.locator('.card').evaluateAll(els =>
  els.map(e => Number((e.textContent ?? '').match(/\$(\d+(?:\.\d+)?)/)?.[1] ?? NaN)));

test.describe('desktop', () => {
  test.beforeEach(({}, info) => test.skip(info.project.name !== 'desktop', 'desktop layout'));

  test('facet filter narrows results and clear restores them', async ({ page }) => {
    await openPage(page, 'basic');
    await expect(range(page)).toContainText('of 30');
    await page.locator('.sidebar .facet-opt', { hasText: 'Planter' }).first().click();
    await expect(range(page)).toContainText('of 8');
    await page.locator('.sidebar-clear').click();
    await expect(range(page)).toContainText('of 30');
  });

  test('price band filters by price', async ({ page }) => {
    await openPage(page, 'basic');
    await page.locator('.sidebar .facet-opt', { hasText: '$0 – $20' }).click();
    await expect(range(page)).not.toContainText('of 30');
    for (const p of await prices(page)) expect(p).toBeLessThanOrEqual(20);
  });

  test('sort by price reorders the page', async ({ page }) => {
    await openPage(page, 'basic');
    await page.locator('.sort select').selectOption('price_asc');
    const asc = await prices(page);
    expect(asc).toEqual([...asc].sort((a, b) => a - b));
    await page.locator('.sort select').selectOption('price_desc');
    const desc = await prices(page);
    expect(desc).toEqual([...desc].sort((a, b) => b - a));
  });

  test('pagination moves between pages', async ({ page }) => {
    await openPage(page, 'basic');
    const first = await titles(page);
    await page.locator('.pagination .page-num', { hasText: '2' }).click();
    await expect(range(page)).toContainText('Showing 13–24 of 30');
    expect(await titles(page)).not.toEqual(first);
    await page.locator('.pagination button', { hasText: 'Prev' }).click();
    await expect(range(page)).toContainText('Showing 1–12 of 30');
  });

  test('search updates ?q= and a ?q= link runs that search', async ({ page }) => {
    await openPage(page, 'basic');
    await page.locator('.search-input').fill('soil');
    await page.locator('.search-btn').click();
    await expect(range(page)).toContainText('for “soil”');
    expect(new URL(page.url()).searchParams.get('q')).toBe('soil');

    await openPage(page, 'basic', '?q=tool');
    await expect(range(page)).toContainText('for “tool”');
  });

  test('typeahead suggestion runs a search', async ({ page }) => {
    await openPage(page, 'basic');
    await page.locator('.search-input').pressSequentially('pla');
    const sugg = page.locator('#hero-suggestions [role="option"], #hero-suggestions li').first();
    await expect(sugg).toBeVisible();
    await sugg.click();
    await expect(range(page)).toContainText('for “planter”');
  });

  test('header search box searches too', async ({ page }) => {
    await openPage(page, 'basic');
    await page.locator('.nav-search input').fill('moss');
    await page.locator('.nav-search input').press('Enter');
    await expect(range(page)).toContainText('for “moss”');
  });

  test('quick view opens on card click and closes', async ({ page }) => {
    await openPage(page, 'basic');
    await cards(page).first().click();
    await expect(page.locator('.qv')).toBeVisible();
    await page.locator('.qv-close').click();
    await expect(page.locator('.qv')).toHaveCount(0);
  });

  test('chat sends a message and shows the answer with products', async ({ page }) => {
    await openPage(page, 'chat');
    await page.locator('.chat-fab').click();
    await page.locator('.chat-input').fill('Low light plants?');
    await page.locator('.chat-send').click();
    await expect(page.locator('.chat-panel')).toContainText('Here are two easy picks.');
    await expect(page.locator('.chat-card')).toHaveCount(2);
  });

  test('pipeline tabs switch source and counts', async ({ page }) => {
    await openPage(page, 'pipeline');
    await expect(page.locator('.result-tab')).toHaveCount(3);
    await expect(range(page)).toContainText('of 30');
    await page.locator('.result-tab', { hasText: 'Gear' }).click();
    await expect(page.locator('.result-tab.tab-on')).toContainText('Gear');
    await expect(range(page)).toContainText('of 15');
  });
});

test.describe('mobile', () => {
  test.beforeEach(({}, info) => test.skip(info.project.name !== 'mobile', 'mobile layout'));

  test('filters open in a drawer and apply', async ({ page }) => {
    await openPage(page, 'basic');
    await expect(page.locator('.sidebar')).toBeHidden();
    await page.locator('.hamburger-btn').click();
    await expect(page.locator('.drawer')).toBeVisible();
    await page.locator('.drawer .facet-opt', { hasText: 'Tool' }).first().click();
    await page.locator('.drawer-apply').click();
    await expect(page.locator('.drawer')).toHaveCount(0);
    await expect(range(page)).toContainText('of 7');
  });
});
