// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Override contract (docs/style.md §4.5): a rule in a later cascade layer
 * beats built-in styles for the same property, whatever their specificity.
 * For every public class, a single-class rule in isp-page must win.
 */
import { test, expect } from '@playwright/test';
import { openPage } from './support';
import { PUBLIC_CLASSES, PUBLIC_VARIABLES } from '../src/lib/styles/stylingApi';

// Present on the hero-gradient fixture (announcement, hero text, sidebar, grid, pagination).
// isp-section takes no box and isp-hero__media only exists on image heroes.
const SKIP = new Set(['isp-section', 'isp-hero__media']);

test.beforeEach(({}, info) => test.skip(info.project.name !== 'desktop', 'one width is enough for the cascade'));

test('a single-class rule in isp-page overrides every public class', async ({ page }) => {
  await openPage(page, 'hero-gradient');
  const classes = PUBLIC_CLASSES.map(c => c.name).filter(n => !SKIP.has(n));
  const css = classes.map(n => `.${n} { outline-color: rgb(1, 2, 3); color: rgb(4, 5, 6); }`).join('\n');
  await page.addStyleTag({ content: `@layer isp-page {\n${css}\n}` });

  for (const name of classes) {
    const el = page.locator(`.${name}`).first();
    await expect(el, `.${name} is on the fixture page`).toHaveCount(1);
    const color = await el.evaluate(e => getComputedStyle(e).color);
    expect(color, `.${name}`).toBe('rgb(4, 5, 6)');
  }
});

test('isp-site and isp-theme rules lose to isp-page, and all beat built-in styles', async ({ page }) => {
  await openPage(page, 'hero-gradient');
  await page.addStyleTag({ content: `
    @layer isp-page  { .isp-card__title { color: rgb(30, 30, 30); } }
    @layer isp-site  { .isp-card .isp-card__title { color: rgb(20, 20, 20); } .isp-card__price { color: rgb(21, 21, 21); } }
    @layer isp-theme { html body .isp-page .isp-card__title { color: rgb(10, 10, 10); } .isp-card__badge { color: rgb(11, 11, 11); } }
  ` });
  const color = (sel: string) => page.locator(sel).first().evaluate(e => getComputedStyle(e).color);
  expect(await color('.isp-card__title')).toBe('rgb(30, 30, 30)');   // page beats site and theme despite lower specificity
  expect(await color('.isp-card__price')).toBe('rgb(21, 21, 21)');   // site beats built-in
  expect(await color('.isp-card__badge')).toBe('rgb(11, 11, 11)');   // theme beats built-in
});

test('public variables can be overridden on the page root', async ({ page }) => {
  await openPage(page, 'hero-gradient');
  await page.addStyleTag({ content: '@layer isp-page { .isp-page { --accent: rgb(7, 8, 9); --price-color: rgb(9, 8, 7); } }' });
  const bg = await page.locator('.search-btn').evaluate(e => getComputedStyle(e).backgroundColor);
  // Inline theme variables sit on the same element; the page rule must still be able to win,
  // so the theme writes them with lower precedence than custom CSS (see themeVars).
  expect(bg).toBe('rgb(7, 8, 9)');
  const price = await page.locator('.isp-card__price').first().evaluate(e => getComputedStyle(e).color);
  expect(price).toBe('rgb(9, 8, 7)');
  expect(PUBLIC_VARIABLES.length).toBeGreaterThan(10);
});

test('page custom CSS from the backend is served in isp-page and wins', async ({ page }) => {
  await openPage(page, 'custom-css');
  const title = page.locator('.isp-card__title').first();
  expect(await title.evaluate(e => getComputedStyle(e).color)).toBe('rgb(7, 8, 9)');
  const accent = await page.locator('.isp-page').evaluate(e => getComputedStyle(e).getPropertyValue('--accent').trim());
  expect(accent).toBe('rgb(200, 0, 0)');
  // layered, after the theme
  const tags = await page.locator('style[data-isp-theme], style[data-isp-css]').evaluateAll(
    els => els.map(e => e.getAttribute('data-isp-css') ?? 'theme'));
  expect(tags).toEqual(['theme', 'page']);
  expect(await page.locator('style[data-isp-css="page"]').textContent()).toContain('@layer isp-page');
});

test('compiled CSS cannot break out of its <style> element', async ({ page }) => {
  await openPage(page, 'forged-css');
  expect(await page.evaluate(() => (window as any).__pwned)).toBeUndefined();
  await expect(page.locator('style[data-isp-css="page"]')).toHaveCount(1);
});
