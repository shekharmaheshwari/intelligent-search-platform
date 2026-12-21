// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Content sections on a published site page (docs/style.md PR 7). */
import { test, expect } from '@playwright/test';

test.beforeEach(async ({ page }) => {
  await page.route(url => !['127.0.0.1', 'localhost'].includes(url.hostname), r => r.abort());
});

test('screenshot content page visit', async ({ page }) => {
  await page.goto('/s/garden/visit');
  await page.evaluate(() => document.fonts.ready);
  await expect(page).toHaveScreenshot('content-visit.png', { fullPage: true });
});

test.describe('desktop', () => {
  test.beforeEach(({}, info) => test.skip(info.project.name !== 'desktop', 'one width is enough'));

  test('every content section renders in order', async ({ page }) => {
    await page.goto('/s/garden/visit');
    const order = await page.locator('.isp-page [class*="isp-"][class*="--"]').evaluateAll(els =>
      [...new Set(els.map(e => [...e.classList].find(c => /^isp-[a-z-]+--/.test(c))!.split('--')[0]))]);
    for (const name of ['isp-product-rail', 'isp-info-strip', 'isp-feature-cards', 'isp-image-text', 'isp-columns', 'isp-event-list',
                        'isp-link-cards', 'isp-banner', 'isp-newsletter']) expect(order, name).toContain(name);
    expect(order.indexOf('isp-feature-cards')).toBeLessThan(order.indexOf('isp-link-cards'));
  });

  test('cards, markdown and links', async ({ page }) => {
    await page.goto('/s/garden/visit');
    await expect(page.locator('.isp-feature-cards__card')).toHaveCount(3);
    await expect(page.locator('.isp-feature-cards__card a.btn').first()).toHaveText('Shop pond');
    await expect(page.locator('.isp-image-text strong')).toHaveText('most of our plants');
    await expect(page.locator('.isp-image-text a[href="/s/garden/about"]')).toHaveText('our story');
    await expect(page.locator('.isp-columns__column')).toHaveCount(2);
    await expect(page.locator('.isp-columns__column h2').nth(1)).toHaveText('Access');
    await expect(page.locator('.isp-event-list .n')).toHaveText(['01', '02']);
    await page.locator('.isp-link-cards__card', { hasText: 'Seeds' }).click();
    await expect(page).toHaveURL(/\/s\/garden\/shop\?q=seed$/);
  });

  test('columns sit side by side on desktop', async ({ page }) => {
    await page.goto('/s/garden/visit');
    const [a, b] = await page.locator('.isp-columns__column').evaluateAll(els => els.map(e => e.getBoundingClientRect().top));
    expect(Math.abs(a - b)).toBeLessThan(2);
  });

  test('product rail is searched on the server and links to the site search', async ({ page, request }) => {
    // In the HTML before any script runs.
    const html = await (await request.get('/s/garden/visit')).text();
    expect(html).toMatch(/class="[^"]*isp-product-rail__title[^"]*">New planters</);
    expect(html).not.toMatch(/isp-product-rail__title[^"]*">Broken rail/);    // failing source: hidden
    await page.goto('/s/garden/visit');
    await expect(page.getByText('Broken rail')).toHaveCount(0);
    const rail = page.locator('.isp-product-rail');
    await expect(rail).toHaveCount(1);
    await expect(rail.locator('li')).toHaveCount(4);
    await expect(rail.locator('li').first()).toContainText(/planter/i);
    const all = rail.locator('.isp-product-rail__all');
    await expect(all).toHaveText('Shop planters →');
    await all.click();
    await expect(page).toHaveURL(/\/s\/garden\/shop\?q=planter$/);
  });

  test('newsletter posts to the provider', async ({ page }) => {
    await page.goto('/s/garden/visit');
    const form = page.locator('.isp-newsletter form');
    await expect(form).toHaveAttribute('action', 'https://list.test/subscribe');
    await expect(form.locator('input[type=email]')).toHaveAttribute('required', '');
  });
});

test('columns stack on a phone', async ({ page }, info) => {
  test.skip(info.project.name === 'desktop', 'narrow widths only');
  await page.goto('/s/garden/visit');
  const [a, b] = await page.locator('.isp-columns__column').evaluateAll(els => els.map(e => e.getBoundingClientRect().top));
  expect(b).toBeGreaterThan(a + 10);
});

test('a single-class rule in isp-page overrides every content class', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'one width is enough for the cascade');
  const { CONTENT_CLASSES } = await import('../src/lib/styles/stylingApi');
  await page.goto('/s/garden/visit');
  const names = CONTENT_CLASSES.map(c => c.name).filter(n => n !== 'isp-spacer');   // spacer has no text
  await page.addStyleTag({ content: `@layer isp-page {\n${names.map(n => `.${n} { color: rgb(4, 5, 6); }`).join('\n')}\n}` });
  for (const n of [...names, 'isp-spacer']) await expect(page.locator(`.${n}`).first(), `.${n} is on the page`).toHaveCount(1);
  for (const n of names) {
    expect(await page.locator(`.${n}`).first().evaluate(e => getComputedStyle(e).color), `.${n}`).toBe('rgb(4, 5, 6)');
  }
});
