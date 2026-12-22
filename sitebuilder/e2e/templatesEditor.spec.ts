// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Editable templates: the Templates screen, editing in the builder, saving a page as one, and using one. */
import { test, expect, type Page, type Route } from '@playwright/test';
import { templateSections } from '../src/lib/templates/pageTemplates';

test.beforeEach(({}, info) => test.skip(info.project.name !== 'desktop', 'one width is enough'));

const HERO = { id: 'hero', role: 'hero', type: 'hero', region: 'lead', visible: true, placeholder: true,
               content: { title: 'Plant shop page' }, style: { variant: 'centered', settings: { search: false } } };
const tpl = (over: object = {}) => ({ id: 't1', name: 'Plant page', created_at: '', updated_at: '',
  package: { format: 1, name: 'Plant page', description: 'For plant care pages', kind: 'content', layout: { aside: 'hidden', sections: [HERO] },
             look: { accent_color: '#2f6b3a', theme: { font: 'lora' }, theme_css: null,
                     custom_css: { lang: 'css', source: '.isp-hero { color: #2f6b3a; }', compiled: '.isp-hero{color:#2f6b3a}', hash: 'h' } } }, ...over });

interface Api { templates: any[]; puts: any[]; posts: any[]; pagePuts: any[] }

async function mockIsp(page: Page, pages: any[] = []): Promise<Api> {
  const api: Api = { templates: [tpl()], puts: [], posts: [], pagePuts: [] };
  await page.route('**/v1/**', (route: Route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    const body = () => req.postDataJSON();
    if (path === '/v1/site-templates' && req.method() === 'GET') return route.fulfill({ json: api.templates });
    if (path === '/v1/site-templates' && req.method() === 'POST') {
      api.posts.push(body());
      const rec = { id: `t${api.templates.length + 1}`, name: body().name, package: body(), created_at: '', updated_at: '' };
      api.templates.unshift(rec);
      return route.fulfill({ status: 201, json: rec });
    }
    const m = path.match(/^\/v1\/site-templates\/(.+)$/);
    if (m && req.method() === 'GET') return route.fulfill({ json: api.templates.find(t => t.id === m[1]) ?? {} , status: api.templates.some(t => t.id === m[1]) ? 200 : 404 });
    if (m && req.method() === 'PUT') { api.puts.push(body()); return route.fulfill({ json: { ...tpl(), name: body().name, package: body() } }); }
    if (m && req.method() === 'DELETE') { api.templates = api.templates.filter(t => t.id !== m[1]); return route.fulfill({ status: 204 }); }
    if (path.startsWith('/v1/pages/') && req.method() === 'PUT') { api.pagePuts.push(body().config); return route.fulfill({ json: { ...pages[0], config: body().config } }); }
    if (path === '/v1/pages') return route.fulfill({ json: pages });
    return route.fulfill({ json: [] });
  });
  return api;
}

test('the Templates screen lists yours and the built-in ones, and copies a built-in one to edit', async ({ page }) => {
  const api = await mockIsp(page);
  await page.goto('/templates');
  await expect(page.getByText('Plant page')).toBeVisible();
  await page.getByRole('button', { name: 'Copy Home to edit' }).click();
  await expect(page).toHaveURL(/\/builder\?template=t2$/);
  expect(api.posts[0]).toMatchObject({ name: 'Home (copy)', kind: 'content' });
  await expect(page.getByRole('button', { name: 'Save template' })).toBeVisible();
});

test('a template is edited in the builder and saved as a template, not a page', async ({ page }) => {
  const api = await mockIsp(page);
  await page.goto('/builder?template=t1');
  const frame = page.frameLocator('iframe');
  await expect(frame.locator('.isp-hero__title')).toHaveText('Plant shop page');
  await expect(page.locator('.props-header')).toHaveText('Template Settings');
  // no page-only things
  for (const gone of ['.url-bar', '.notice', '.btn-settings + .btn-publish:has-text("Publish")']) await expect(page.locator(gone)).toHaveCount(0);
  await expect(page.getByText('Sample: not live yet')).toHaveCount(0);

  // the template's look: colours, theme and CSS are edited here too
  await page.locator('.scheme[title="Forest"]').click();
  await page.getByLabel('Custom CSS').fill('.isp-hero__title { letter-spacing: 1px; }');
  await expect(page.locator('.props-body .section-label', { hasText: 'Themes' })).toBeVisible();

  await page.getByLabel('Template name').fill('Plant care page');
  await page.getByLabel('Description').fill('Care guides');
  await frame.locator('.isp-hero__title').click();
  await frame.getByRole('button', { name: '+ Add below' }).click();
  await frame.getByRole('button', { name: 'Text', exact: true }).click();
  await page.getByRole('button', { name: 'Save template' }).click();
  await expect(page.getByText('Saved', { exact: true })).toBeVisible();
  expect(api.puts).toHaveLength(1);
  expect(api.puts[0]).toMatchObject({ name: 'Plant care page', description: 'Care guides', kind: 'content' });
  expect(api.puts[0].layout.sections.map((s: any) => s.type)).toEqual(['hero', 'content']);
  expect(api.puts[0].look).toMatchObject({ accent_color: '#15803d', theme: { background: '#f4f7f2' },
    custom_css: { lang: 'css', source: '.isp-hero__title { letter-spacing: 1px; }' } });
  expect(api.pagePuts).toHaveLength(0);
});

test('a page is saved as a template, uses a saved one, and links back to it', async ({ page }) => {
  const record = { id: 'p1', slug: 'visit', url: 'http://localhost/p/p1', index_id: '', pipeline_id: '',
    config: { kind: 'content', page_title: 'Visit', slug: 'visit', index_id: '', pipeline_id: '', site_id: '',
              layout: { aside: 'hidden', sections: templateSections('about', false) } } };
  const api = await mockIsp(page, [record]);
  await page.goto('/builder?page=p1');
  await expect(page.frameLocator('iframe').locator('.isp-hero__title')).toBeVisible();   // loaded
  await page.locator('button.toggle', { hasText: 'Page templates' }).click();
  await page.getByLabel('Template name').fill('Visit page');
  await page.getByRole('button', { name: 'Save this page as a template' }).click();
  await expect(page.getByText('Saved “Visit page”.')).toBeVisible();
  expect(api.posts[0]).toMatchObject({ name: 'Visit page', kind: 'content' });
  expect(api.posts[0].layout.sections.map((s: any) => s.id)).toContain('story');
  expect(api.posts[0].look).toHaveProperty('accent_color');

  page.once('dialog', d => d.accept());
  await page.getByRole('button', { name: 'Use the Plant page template' }).click();
  await expect(page.frameLocator('iframe').locator('.isp-hero__title')).toHaveText('Plant shop page');
  await expect(page.locator('.tpl')).toContainText('Template: Plant page');
  await expect(page.locator('.tpl a')).toHaveAttribute('href', '/builder?template=t1');
  await page.getByRole('button', { name: 'Update' }).click();
  await expect.poll(() => api.pagePuts.length).toBe(1);
  expect(api.pagePuts[0].template_id).toBe('saved:t1');
  expect(api.pagePuts[0]).toMatchObject({ accent_color: '#2f6b3a', theme: { font: 'lora' },
    custom_css: { source: '.isp-hero { color: #2f6b3a; }' } });
});

test('a built-in template is remembered too', async ({ page }) => {
  const record = { id: 'p1', slug: 'x', url: 'http://localhost/p/p1', index_id: '', pipeline_id: '',
    config: { kind: 'content', page_title: 'X', slug: 'x', index_id: '', pipeline_id: '', site_id: '', template_id: 'builtin:about',
              layout: { aside: 'hidden', sections: templateSections('about', false) } } };
  await mockIsp(page, [record]);
  await page.goto('/builder?page=p1');
  await expect(page.locator('.tpl')).toContainText('Template: About / Visit (built in)');
  await expect(page.locator('.tpl a')).toHaveText('Copy it to make your own ↗');
});
