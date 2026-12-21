// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Sites console: the Look menus keep showing what was chosen. */
import { test, expect } from '@playwright/test';

test('the Look menus show the current choice and say when to save', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'one width is enough');
  let config: Record<string, unknown> = { name: 'Garden', slug: 'garden', accent_color: '#6366f1', theme: {}, shared: [],
    home_page_id: '', search_page_id: '', default_source: null, custom_css: null, theme_css: null };
  const other = { id: 's2', slug: 'other', config: { ...config, name: 'Other', slug: 'other' }, url: '' };
  const rec = () => ({ id: 's1', slug: 'garden', config, url: '' });
  await page.route('**/v1/**', route => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    if (path === '/v1/sites/s1' && req.method() === 'PUT') { config = req.postDataJSON(); return route.fulfill({ json: rec() }); }
    if (path === '/v1/sites') return route.fulfill({ json: [rec(), other] });
    if (path === '/v1/pages') return route.fulfill({ json: [{ id: 'p1', slug: 'home', config: { page_title: 'Home', accent_color: '#ff0000' } }] });
    return route.fulfill({ json: [] });
  });
  const pageMenu = page.getByLabel('Copy colours, fonts and theme CSS from');
  const themeMenu = page.getByLabel('Site theme');
  const status = page.locator('fieldset .status');

  await page.goto('/sites?site=s1');
  await expect(page.getByText('Choose one: copy a page\'s look, or apply a theme.')).toBeVisible();
  await pageMenu.selectOption('p1');
  await expect(pageMenu).toHaveValue('p1');
  await expect(status).toHaveText('Look copied from “Home”. Save the site to keep it.');

  await themeMenu.selectOption({ label: 'Garden' });
  await expect(themeMenu.locator('option:checked')).toHaveText('Garden');
  await expect(pageMenu.locator('option:checked')).toHaveText('Choose a page…');
  await page.getByRole('button', { name: 'Save site' }).click();
  await expect(status).toHaveText('“Garden” theme applied to every page. Saved.');

  await page.reload();
  await expect(themeMenu.locator('option:checked')).toHaveText('Garden');
  await expect(status).toBeEmpty();
  // a site still on the standard look is on the Default theme
  await page.locator('.list button.name', { hasText: 'Other' }).click();
  await expect(themeMenu.locator('option:checked')).toHaveText('Default');
});
