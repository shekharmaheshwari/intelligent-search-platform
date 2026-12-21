// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Page templates and product rails in the builder preview (docs/style.md PR 8). */
import { test, expect, type Page } from '@playwright/test';
import { templateSections } from '../src/lib/templates/pageTemplates';
import { INDEX_ID } from './fixtures/pages.mjs';

test.beforeEach(async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'one width is enough');
  await page.route(url => !['127.0.0.1', 'localhost'].includes(url.hostname), r => r.abort());
});

const CARD = { image_field: 'images', title_field: 'title', price_field: 'price', subtitle_field: 'vendor',
               badge_field: 'product_type', url_field: 'url', show_price: true, show_in_stock: true };

async function preview(page: Page, sections: unknown[]) {
  await page.goto('/preview');
  await expect(page.getByText('Choose an index or pipeline')).toBeVisible();     // listening
  const config = { kind: 'content', index_id: '', pipeline_id: '', page_title: 'T', card: CARD, layout: { aside: 'hidden', sections } };
  await page.evaluate(c => window.postMessage({ type: 'isp-preview-config', config: c }, window.location.origin), config as any);
}

test('the Home template previews with its sample text', async ({ page }) => {
  await preview(page, templateSections('home', false));
  await expect(page.locator('.isp-hero__title')).toHaveText('Your store, in one line');
  await expect(page.locator('.isp-feature-cards__card')).toHaveCount(3);
  await expect(page.locator('[data-placeholder="true"]').first()).toBeVisible();
});

test('a product rail loads in the preview', async ({ page }) => {
  const rail = { id: 'r', role: 'r', type: 'product-rail', region: 'tail', visible: true,
                 content: { title: 'Planters', query: 'planter', count: 3, source: { index_id: INDEX_ID } },
                 style: { variant: 'grid', settings: {} } };
  await preview(page, [rail]);
  await expect(page.locator('.isp-product-rail li')).toHaveCount(3);
  await expect(page.locator('.isp-product-rail__all')).toHaveCount(0);           // no site search page in the preview
});
