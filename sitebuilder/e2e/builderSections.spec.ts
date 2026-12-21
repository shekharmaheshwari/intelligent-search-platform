// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Builder on a page made of sections: real preview, sections first, site address, sample text. */
import { readFileSync } from 'node:fs';
import { test, expect, type Page } from '@playwright/test';
import { templateSections } from '../src/lib/templates/pageTemplates';

test.beforeEach(({}, info) => test.skip(info.project.name !== 'desktop', 'one width is enough'));

const page1 = (extra: object) => ({ id: 'p1', index_id: '', pipeline_id: '', slug: 'visit', url: 'http://localhost/p/p1',
  config: { kind: 'content', page_title: 'Visit', slug: 'visit', index_id: '', pipeline_id: '', site_id: 's1',
            layout: { aside: 'hidden', sections: templateSections('about', true) }, ...extra } });
const SITE = { id: 's1', slug: 'garden', url: 'http://localhost/s/garden',
               config: { name: 'Garden', slug: 'garden', accent_color: '#2f6b3a', theme: {}, shared: [], home_page_id: '', search_page_id: '', default_source: null } };

async function mockIsp(page: Page, record: ReturnType<typeof page1>, shared: object[] = [], look: object = {}) {
  const saved: any[] = [];
  await page.route('**/v1/**', route => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    if (req.method() === 'PUT') { const config = req.postDataJSON(); saved.push(config); return route.fulfill({ json: { ...record, config } }); }
    if (path === '/v1/pages') return route.fulfill({ json: [record] });
    if (path === '/v1/sites') return route.fulfill({ json: [{ ...SITE, config: { ...SITE.config, shared, ...look } }] });
    return route.fulfill({ json: [] });
  });
  return saved;
}

test('a content page opens on the real page, with its sections first and its site address', async ({ page }) => {
  await mockIsp(page, page1({}));
  await page.goto('/builder?page=p1');
  await expect(page.frameLocator('iframe').locator('.isp-hero__title')).toBeVisible();
  await expect(page.locator('.block-wrap')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Edit blocks' })).toHaveCount(0);
  await expect(page.locator('.url-link')).toHaveAttribute('href', 'http://localhost/s/garden/visit');
  const labels = await page.locator('.props-body .section-label').allTextContents();
  expect(labels.indexOf('Layout & sections')).toBeLessThan(labels.indexOf('Colours'));
  expect(labels.filter(l => l === 'Layout & sections')).toHaveLength(1);
});

test('sample sections are marked, and can be used as they are', async ({ page }) => {
  const saved = await mockIsp(page, page1({}));
  await page.goto('/builder?page=p1');
  const hero = page.locator('.section[data-section-id="hero"]');
  const notice = page.locator('.notice');
  await expect(notice).toContainText('sections still have sample text');
  await expect(hero.getByText('Sample: not live yet')).toBeVisible();
  await hero.locator('button.name').click();
  await hero.getByRole('button', { name: 'Use this text' }).click();
  await expect(hero.getByText('Sample: not live yet')).toHaveCount(0);
  await notice.getByRole('button', { name: 'Use all sample text' }).click();
  await expect(notice).toHaveCount(0);
  await page.getByRole('button', { name: 'Update' }).click();
  await expect.poll(() => saved.length).toBe(1);
  expect(JSON.stringify(saved[0])).not.toContain('"placeholder":true');
});

test('a search page with sections opens in the preview but can still edit its blocks', async ({ page }) => {
  await mockIsp(page, page1({ kind: 'search', index_id: 'i1', layout: { aside: 'left', sections: [
    { id: 'results', role: 'results', type: 'results', region: 'main', visible: true, content: {}, style: { variant: 'grid', settings: {} } }] } }));
  await page.goto('/builder?page=p1');
  await page.getByRole('button', { name: 'Edit blocks' }).click();
  await expect(page.locator('.block-wrap').first()).toBeVisible();
});

test('the Pages screen opens a page at its site address', async ({ page }) => {
  await mockIsp(page, page1({ facets: [], accent_color: '#2f6b3a' }));
  await page.goto('/console');
  await expect(page.locator('.btn-open')).toHaveAttribute('href', 'http://localhost/s/garden/visit');
});

test('only the section chosen in the sidebar is outlined on the page and scrolled to', async ({ page }) => {
  await mockIsp(page, page1({}));
  await page.goto('/builder?page=p1');
  const frame = page.frameLocator('iframe');
  const outlined = frame.locator('[data-preview-focus]');
  await expect(frame.locator('.isp-hero__title')).toBeVisible();
  await expect(outlined).toHaveCount(0);

  const panel = (id: string) => page.locator(`.props-body [data-section-id="${id}"]`);
  await panel('cols').locator('> .section-head .name').click();
  await expect(outlined).toHaveAttribute('data-section', 'cols');
  await expect(frame.locator('[data-section="cols"] > *').first()).toBeInViewport({ ratio: 0.5 });
  await panel('hero').hover();                      // pointing at another one changes nothing
  await expect(outlined).toHaveCount(1);
  await expect(outlined).toHaveAttribute('data-section', 'cols');

  // a section inside a column
  const child = panel('cols').locator('.child').first();
  const childId = (await child.getAttribute('data-section-id'))!;
  await child.locator('.name').click();
  await expect(outlined).toHaveAttribute('data-section', childId);
  await child.getByRole('button', { name: 'Use this text' }).click();
  await expect(outlined).toHaveAttribute('data-section', childId);

  await panel('cols').locator('> .section-head .name').click();   // closed
  await expect(outlined).toHaveCount(0);
});

test('clicking a section on the page opens it in the sidebar', async ({ page }) => {
  await mockIsp(page, page1({}));
  await page.goto('/builder?page=p1');
  const frame = page.frameLocator('iframe');
  const open = page.locator('.props-body .section.open');
  await frame.locator('.isp-hero__title').click();
  await expect(open).toHaveAttribute('data-section-id', 'hero');
  await expect(open.locator('.section-body')).toBeInViewport();
  await expect(frame.locator('[data-preview-focus]')).toHaveAttribute('data-section', 'hero');

  // inside a column: its columns section opens, and the section in it
  const child = frame.locator('[data-section="cols"] [data-section]').first();
  const childId = (await child.getAttribute('data-section'))!;
  await child.locator('> *').first().click();
  await expect(open).toHaveAttribute('data-section-id', 'cols');
  await expect(open.locator('.child.open')).toHaveAttribute('data-section-id', childId);
  await expect(frame.locator('[data-preview-focus]')).toHaveAttribute('data-section', childId);
});

test('clicking a shared section says it belongs to the site, and links stay in the preview', async ({ page }) => {
  await mockIsp(page, page1({}), [{ id: 'header', role: 'header', type: 'header', region: 'top', visible: true,
    content: { logo_text: 'Garden', links: [{ label: 'Shop', url: '/shop' }] }, style: { variant: 'logo-left', settings: { search: 'none' } } }]);
  await page.goto('/builder?page=p1');
  const frame = page.frameLocator('iframe');
  await frame.getByRole('link', { name: 'Shop' }).first().click();
  await expect(page.locator('.pane .note')).toContainText('shared by every page in Garden');
  await expect(frame.locator('.isp-hero__title')).toBeVisible();
  await expect(page.locator('.props-body .section.open')).toHaveCount(0);
});

test('the toolbar on the page adds, moves and removes sections', async ({ page }) => {
  await mockIsp(page, page1({}));
  await page.goto('/builder?page=p1');
  const frame = page.frameLocator('iframe');
  const bar = frame.getByRole('toolbar');
  const main = page.locator('.region[data-region="main"] > .section');
  const order = () => main.evaluateAll(els => els.map(e => (e as HTMLElement).dataset.sectionId));

  await frame.locator('[data-section="story"] > *').first().click();
  await expect(bar).toBeVisible();
  await expect(bar.getByRole('button', { name: 'Move up' })).toBeDisabled();
  await bar.getByRole('button', { name: '+ Add below' }).click();
  await bar.getByRole('button', { name: 'Feature cards' }).click();
  await expect.poll(order).toEqual(['story', 'feature-cards', 'info', 'cols']);
  await expect(page.locator('.section.open')).toHaveAttribute('data-section-id', 'feature-cards');
  await expect(frame.locator('[data-section="feature-cards"] .isp-feature-cards__card').first()).toBeInViewport();
  await expect(bar).toHaveAttribute('aria-label', 'Feature cards section');

  await bar.getByRole('button', { name: 'Move down' }).click();
  await expect.poll(order).toEqual(['story', 'info', 'feature-cards', 'cols']);
  await bar.getByRole('button', { name: 'Remove' }).click();             // sample text: no question asked
  await expect.poll(order).toEqual(['story', 'info', 'cols']);
  await expect(bar).toHaveCount(0);

  // your own text: asks first
  await page.locator('.section[data-section-id="story"] button.name').click();
  await page.getByRole('button', { name: 'Use this text' }).click();
  page.once('dialog', d => d.dismiss());
  await bar.getByRole('button', { name: 'Remove' }).click();
  expect(await order()).toEqual(['story', 'info', 'cols']);
  page.once('dialog', d => d.accept());
  await bar.getByRole('button', { name: 'Remove' }).click();
  await expect.poll(order).toEqual(['info', 'cols']);
});

test('the toolbar adds inside a column, after the chosen section', async ({ page }) => {
  await mockIsp(page, page1({}));
  await page.goto('/builder?page=p1');
  const frame = page.frameLocator('iframe');
  await frame.locator('[data-section="cols-1"] > *').first().click();
  await frame.getByRole('button', { name: '+ Add below' }).click();
  await frame.getByRole('button', { name: 'Text', exact: true }).click();
  await expect(page.locator('.column[data-column="1"] .child')).toHaveCount(2);
  await expect(page.locator('.column[data-column="2"] .child')).toHaveCount(1);
  await expect(frame.locator('[data-section="cols"]').getByText('Write something here.')).toBeVisible();
});

test('a page says which theme and site its look comes from, and links there', async ({ page, context }) => {
  const garden = JSON.parse(readFileSync(new URL('../src/themes/garden.json', import.meta.url), 'utf8'));
  const themed = { theme: garden.theme, accent_color: garden.accent_color, theme_css: garden.custom_css };
  await mockIsp(page, page1({}), [], themed);
  await page.goto('/builder?page=p1');
  await expect(page.locator('.look')).toContainText('Look: Garden theme, from Garden');
  const [tab] = await Promise.all([context.waitForEvent('page'), page.locator('.look a').click()]);
  await expect(tab).toHaveURL(/\/sites\?site=s1#look$/);
});
