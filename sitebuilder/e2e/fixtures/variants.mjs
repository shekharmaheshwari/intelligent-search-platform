// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Pages with explicit layouts that use the section variants and theme settings
 * from docs/style.md PR 4. Served next to PAGES; recorded by variants.spec.ts.
 */
import { INDEX_ID } from './pages.mjs';
import { MOCK_URL } from '../mock-isp/catalog.mjs';

const base = {
  index_id: INDEX_ID, pipeline_id: '',
  page_title: 'Garden Store', logo_text: 'Garden Store', slug: '',
  accent_color: '#2f6b3a',
  facets: ['product_type', 'vendor'],
  card: {
    image_field: 'images', title_field: 'title', price_field: 'price',
    subtitle_field: 'vendor', badge_field: 'product_type', url_field: 'url',
    show_price: true, show_in_stock: true,
  },
  grid: { desktop: 4, tablet: 2, mobile: 1, per_page: 12 },
  features: { ai_overview: false, image_search: false },
};

const sec = (id, type, region, variant, content = {}, settings = {}) =>
  ({ id, role: id, type, region, visible: true, content, style: { variant, settings } });

const header = (variant = 'logo-left', settings = {}) => sec('header', 'header', 'top', variant, {
  logo_text: 'Garden Store',
  links: [{ label: 'Shop all', url: '/shop' }, { label: 'Plants', url: '/plants' }, { label: 'Pots', url: '/pots' },
          { label: 'Bad link', url: 'javascript:alert(1)' }],
  cart_url: '/cart',
}, settings);
const results = sec('results', 'results', 'main', 'grid');
const footer  = sec('footer', 'footer', 'bottom', 'simple', { text: 'Garden footer' });

const page = (sections, { theme = {}, aside = 'left', ...extra } = {}) => ({
  ...base, ...extra,
  theme: { font: 'system', background: '#f6f3ec', surface: '#fffdf8', text_color: '#1d2a20', ...theme },
  layout: { aside, sections },
});

export const VARIANT_PAGES = {
  // Grounded-Gardens-like: rotating bar, centred logo with links, split hero, top filter bar.
  'garden': page([
    sec('announcement', 'announcement', 'top', 'rotating',
        { messages: ['Free local pickup', 'New arrivals every Friday', 'Plant care workshop Sunday'] },
        { interval: 3, arrows: true }),
    header('logo-center', { search: 'icon' }),
    sec('hero', 'hero', 'lead', 'media-right', {
      eyebrow: 'Spring collection', title: 'Grow something good', subtitle: 'Hardy plants and handmade pots.',
      image: `${MOCK_URL}/img/7.svg`,
      buttons: [{ label: 'Shop plants', url: '/plants' }, { label: 'Visit us', url: '#visit' }],
      chips: [{ label: 'Ferns', query: 'fern' }, 'planter', { label: 'Succulents', query: 'succulent' }],
      meta: 'Open daily 9–6',
    }, { background: 'plain', title_size: 'l', count_chip: true, search: false }),
    sec('filters', 'filters', 'main', 'top-bar', {}, { show_count: true, sort_in_bar: true }),
    results, footer,
  ], { theme: { badge_position: 'top-right', chip_style: 'soft', eyebrow_case: 'upper', in_stock: '#2f6b3a', sold_out: '#9a3412' } }),

  // Image-left hero with its search box, sidebar on the right, 5 image-only columns.
  'gallery': page([
    header('minimal'),
    sec('hero', 'hero', 'lead', 'media-left', {
      title: 'The gallery', subtitle: 'Browse by picture.', image: `${MOCK_URL}/img/3.svg`,
    }, { background: 'gradient', title_size: 'm' }),
    sec('filters', 'filters', 'aside', 'sidebar'),
    results, footer,
  ], { aside: 'right', grid: { ...base.grid, desktop: 5 }, theme: { card_layout: 'image-only' } }),

  // Filters only in the drawer, opened from a button above the results.
  'drawer': page([
    header('logo-left', { search: 'box', sticky: false }),
    sec('filters', 'filters', 'main', 'drawer'),
    results, footer,
  ], { theme: { font_heading: 'oswald', font_body: 'work_sans' } }),
};
