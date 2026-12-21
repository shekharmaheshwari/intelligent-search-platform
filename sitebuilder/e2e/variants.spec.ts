// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Section variants and theme settings (docs/style.md PR 4): rotating
 * announcement, header links/icons, split hero, top filter bar, drawer filters,
 * right aside, image-only cards, 5 columns, heading/body fonts, badge position.
 */
import { test, expect, type Page } from '@playwright/test';
import { VARIANT_PAGES } from './fixtures/variants.mjs';
import { openPage, settle } from './support';

const desktopOnly = (name: string) => test.skip(name !== 'desktop', 'behaviour checked at desktop width');

test.describe('screenshots', () => {
  // The rotating announcement holds still with reduced motion, so shots are stable.
  test.use({ reducedMotion: 'reduce' });
  for (const id of Object.keys(VARIANT_PAGES)) {
    test(`variant page ${id}`, async ({ page }) => {
      await openPage(page, id);
      await expect(page).toHaveScreenshot(`variant-${id}.png`, { fullPage: true });
    });
  }
});

const style = (page: Page, sel: string, prop: string) =>
  page.locator(sel).first().evaluate((e, p) => getComputedStyle(e).getPropertyValue(p), prop);

test.describe('garden page', () => {
  test.beforeEach(({}, info) => desktopOnly(info.project.name));

  test('announcement rotates and its arrows step', async ({ page }) => {
    await openPage(page, 'garden');
    const item = page.locator('.isp-announcement__item');
    await expect(item).toHaveText('Free local pickup');
    await expect(item).toHaveText('New arrivals every Friday', { timeout: 5000 });   // interval 3s
    await page.getByRole('button', { name: 'Previous announcement' }).click();
    await expect(item).toHaveText('Free local pickup');
  });

  test('announcement does not auto-rotate with reduced motion', async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await openPage(page, 'garden');
    await page.waitForTimeout(3500);
    await expect(page.locator('.isp-announcement__item')).toHaveText('Free local pickup');
  });

  test('header links, cart and search icon', async ({ page }) => {
    await openPage(page, 'garden');
    const links = page.locator('.isp-header__links li');
    await expect(links).toHaveCount(4);
    await expect(page.locator('.isp-header__links a[href="/plants"]')).toHaveText('Plants');
    // an unsafe URL is shown as text, never as a link
    await expect(page.locator('.isp-header__links a[href^="javascript"]')).toHaveCount(0);
    await expect(page.locator('.isp-header__links span', { hasText: 'Bad link' })).toHaveCount(1);
    await expect(page.getByRole('link', { name: 'Cart' })).toHaveAttribute('href', '/cart');
    // search = icon: the box opens from the icon
    await expect(page.locator('.isp-header__search')).toHaveCount(0);
    await page.getByRole('button', { name: 'Search', exact: true }).click();
    await expect(page.locator('.isp-header__search input')).toBeVisible();
    // logo-center: the logo sits in the middle of the bar
    const nav = await page.locator('.isp-header').boundingBox();
    const logo = await page.locator('.isp-header__logo').boundingBox();
    expect(Math.abs(logo!.x + logo!.width / 2 - (nav!.x + nav!.width / 2))).toBeLessThan(2);
  });

  test('split hero: text beside media, count chip, chips search', async ({ page }) => {
    await openPage(page, 'garden');
    await expect(page.locator('.isp-hero__eyebrow')).toHaveText('Spring collection');
    await expect(page.locator('.isp-hero__count')).toHaveText('30 products');
    const text = await page.locator('.isp-hero__title').boundingBox();
    const media = await page.locator('.isp-hero__media').boundingBox();
    expect(media!.x).toBeGreaterThan(text!.x + text!.width);              // media-right
    await expect(page.locator('.isp-hero .search-form')).toHaveCount(0);  // search: false
    await page.locator('.isp-hero__chip', { hasText: 'planter' }).click();
    await expect(page).toHaveURL(/[?&]q=planter\b/);
    await expect(page.locator('.result-range')).toContainText('for “planter”');
  });

  test('top filter bar filters, counts and sorts', async ({ page }) => {
    await openPage(page, 'garden');
    const bar = page.locator('.isp-filters--top-bar');
    await expect(bar.locator('.isp-filters__count')).toHaveText('30 products');
    // sort moved into the bar
    await expect(bar.locator('.isp-filters__sort select')).toBeVisible();
    await expect(page.locator('.isp-results__toolbar .sort')).toHaveCount(0);

    await bar.getByRole('button', { name: 'Vendor' }).click();
    await expect(bar.getByRole('button', { name: 'Vendor' })).toHaveAttribute('aria-expanded', 'true');
    await bar.locator('.facet-opt', { hasText: 'Fern & Co' }).first().click();
    await expect(bar.getByRole('button', { name: /Vendor\s*1/ })).toBeVisible();
    await expect(bar.locator('.isp-filters__count')).not.toHaveText('30 products');
    await page.keyboard.press('Escape');
    await expect(bar.locator('.facet-opt')).toHaveCount(0);
    await bar.getByRole('button', { name: 'Clear all' }).click();
    await expect(bar.locator('.isp-filters__count')).toHaveText('30 products');

    await bar.locator('.isp-filters__sort select').selectOption('price_asc');
    const prices = await page.locator('.card-price').allTextContents();
    const nums = prices.map(p => Number(p.replace(/[^0-9.]/g, '')));
    expect(nums).toEqual([...nums].sort((a, b) => a - b));
  });

  test('theme: badge top-right and stock colours', async ({ page }) => {
    await openPage(page, 'garden');
    expect(await style(page, '.isp-card__badge', 'right')).toBe('10px');
    expect(await style(page, '.isp-card__badge', 'left')).not.toBe('10px');
    expect(await style(page, '.isp-card__stock:not(.out)', 'color')).toBe('rgb(47, 107, 58)');
  });
});

test.describe('gallery and drawer pages', () => {
  test.beforeEach(({}, info) => desktopOnly(info.project.name));

  test('aside on the right, 5 image-only columns', async ({ page }) => {
    await openPage(page, 'gallery');
    const aside = await page.locator('.isp-filters').boundingBox();
    const grid = await page.locator('.isp-results').boundingBox();
    expect(aside!.x).toBeGreaterThan(grid!.x + grid!.width);
    const cols = await style(page, '.isp-results', 'grid-template-columns');
    expect(cols.trim().split(/\s+/)).toHaveLength(5);
    // titles stay in the accessibility tree but take no space
    const title = page.locator('.isp-card__title').first();
    await expect(title).toHaveText(/\w/);
    expect((await page.locator('.isp-card__body').first().boundingBox())!.width).toBeLessThanOrEqual(1);
    // media-left hero keeps its search box
    await expect(page.locator('.isp-hero .search-form')).toBeVisible();
    const text = await page.locator('.isp-hero__title').boundingBox();
    const media = await page.locator('.isp-hero__media').boundingBox();
    expect(media!.x + media!.width).toBeLessThan(text!.x);
    // minimal header: no links
    await expect(page.locator('.isp-header__links')).toHaveCount(0);
  });

  test('drawer filters open from a button; heading and body fonts', async ({ page }) => {
    await openPage(page, 'drawer');
    await expect(page.locator('.isp-filters--drawer')).toBeVisible();
    await page.getByRole('button', { name: /Filters/ }).first().click();
    await expect(page.locator('.drawer')).toBeVisible();
    await page.locator('.drawer .facet-opt', { hasText: 'Fern & Co' }).first().click();
    await page.getByRole('button', { name: 'Close filters' }).click();
    await expect(page.locator('.isp-filters--drawer .n')).toHaveText('1');

    expect(await style(page, '.isp-page', '--font-heading')).toContain('Oswald');
    expect(await style(page, '.isp-page', 'font-family')).toContain('Work Sans');
    expect(await style(page, '.isp-header', 'position')).toBe('relative');   // sticky: false
  });
});

test('the split hero stacks with the image first on mobile', async ({ page }, info) => {
  test.skip(info.project.name !== 'mobile', 'mobile layout');
  await openPage(page, 'garden');
  await settle(page);
  const media = await page.locator('.isp-hero__media').boundingBox();
  const title = await page.locator('.isp-hero__title').boundingBox();
  expect(media!.y + media!.height).toBeLessThanOrEqual(title!.y);
  await expect(page.locator('.isp-filters--top-bar')).toBeHidden();
});
