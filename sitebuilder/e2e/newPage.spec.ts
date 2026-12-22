// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** New pages and sites say which template they start from, and pages show the one they use. */
import { test, expect, type Page } from '@playwright/test';

test.beforeEach(({}, info) => test.skip(info.project.name !== 'desktop', 'one width is enough'));

const SAVED = { id: 't1', name: 'Plant page', created_at: '', updated_at: '',
  package: { name: 'Plant page', description: 'Care guides', kind: 'content', layout: { aside: 'hidden', sections: [
    { id: 'hero', role: 'hero', type: 'hero', region: 'lead', visible: true, content: { title: 'Plant shop page' }, style: { variant: 'centered', settings: {} } }] } } };
const siteCfg = (name: string) => ({ name, slug: 'garden', accent_color: '#6366f1', theme: {}, shared: [], home_page_id: '',
  search_page_id: '', default_source: null, custom_css: null, theme_css: null });
const PAGES = [{ id: 'p1', slug: 'visit', url: '', index_id: '', pipeline_id: '',
  config: { page_title: 'Visit', slug: 'visit', kind: 'content', site_id: 's1', template_id: 'saved:t1', facets: [], chat: {} } }];

async function mock(page: Page) {
  const sitePosts: any[] = [];
  await page.route('**/v1/**', route => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    if (path === '/v1/site-templates') return route.fulfill({ json: [SAVED] });
    if (path === '/v1/site-templates/t1') return route.fulfill({ json: SAVED });
    if (path === '/v1/sites' && req.method() === 'POST') {
      sitePosts.push(req.postDataJSON());
      return route.fulfill({ status: 201, json: { id: 's9', slug: 'fern', config: req.postDataJSON(), url: '' } });
    }
    if (path === '/v1/sites') return route.fulfill({ json: [{ id: 's1', slug: 'garden', config: siteCfg('Garden'), url: '' }] });
    if (path === '/v1/pages') return route.fulfill({ json: PAGES });
    return route.fulfill({ json: [] });
  });
  return { sitePosts };
}

test('New Page asks for a template and opens the builder with it', async ({ page }) => {
  await mock(page);
  await page.goto('/console');
  await expect(page.locator('.tpl-val')).toHaveText('Plant page');          // a page card shows its template
  await page.getByRole('button', { name: '+ New Page' }).first().click();
  const dialog = page.getByRole('dialog', { name: 'New page' });
  await expect(dialog.getByText('Plant page')).toBeVisible();
  await dialog.getByLabel('Page name').fill('Visit us');
  await dialog.getByText('About / Visit').click();
  await expect(dialog.locator('.summary')).toContainText('This page will use About / Visit');
  await dialog.getByRole('button', { name: 'Create page' }).click();
  await expect(page).toHaveURL(/\/builder\?start=builtin%3Aabout&title=Visit\+us$/);
  await expect(page.frameLocator('iframe').locator('.isp-hero__title')).toHaveText('About us');
  await expect(page.locator('.tpl')).toContainText('Template: About / Visit');
});

test('a saved template starts a page in a site', async ({ page }) => {
  await mock(page);
  await page.goto('/builder?start=saved%3At1&site=s1&title=Care');
  await expect(page.frameLocator('iframe').locator('.isp-hero__title')).toHaveText('Plant shop page');
  await expect(page.locator('.tpl')).toContainText('Template: Plant page');
  await expect(page.getByLabel('Site')).toHaveValue('s1');
});

test('a new site chooses its first page template; its pages show theirs', async ({ page }) => {
  const api = await mock(page);
  await page.goto('/sites?site=s1');
  await expect(page.locator('.members')).toContainText('Visit');
  await expect(page.locator('.members')).toContainText('Template: Plant page');
  await page.getByRole('button', { name: '+ Add a page' }).click();
  await expect(page.getByRole('dialog', { name: 'New page' }).getByLabel('Site')).toHaveValue('s1');
  await page.getByRole('button', { name: 'Cancel' }).click();

  await page.getByRole('button', { name: '+ New site' }).click();
  await expect(page.getByText('First page — choose its template')).toBeVisible();
  await expect(page.getByRole('radio', { name: /^Home/ })).toBeChecked();
  await page.locator('form.editor label', { hasText: 'Name' }).locator('input').fill('Fern');
  await page.getByRole('button', { name: 'Create site' }).click();
  await expect(page).toHaveURL(/\/builder\?start=builtin%3Ahome&site=s9&title=Home$/);
  expect(api.sitePosts[0].shared.map((s: any) => s.type)).toEqual(['header', 'footer']);
});
