// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** A site served by the mock ISP at /v1/sites/… (docs/style.md §6). */
import { INDEX_ID } from './pages.mjs';
import { MOCK_URL } from '../mock-isp/catalog.mjs';

const sec = (id, type, region, variant, content = {}, settings = {}) =>
  ({ id, role: id, type, region, visible: true, content, style: { variant, settings } });

const card = {
  image_field: 'images', title_field: 'title', price_field: 'price', subtitle_field: 'vendor',
  badge_field: 'product_type', url_field: 'url', show_price: true, show_in_stock: true,
};

const page = (id, kind, sections, extra = {}) => ({
  id, slug: id, created_at: '', updated_at: '1', url: '',
  index_id: kind === 'search' ? INDEX_ID : '', pipeline_id: '',
  config: { kind, site_id: 'site-1', slug: id, page_title: id[0].toUpperCase() + id.slice(1),
            index_id: kind === 'search' ? INDEX_ID : '', pipeline_id: '', facets: ['product_type', 'vendor'], card,
            grid: { desktop: 4, tablet: 2, mobile: 1, per_page: 12 }, features: { ai_overview: false, image_search: false },
            layout: { aside: 'left', sections }, ...extra },
});

export const SITE = {
  id: 'site-1', slug: 'garden', url: '', created_at: '', updated_at: '1',
  config: {
    name: 'Garden Site', slug: 'garden', accent_color: '#2f6b3a',
    theme: { font: 'system', background: '#f6f3ec', surface: '#fffdf8', text_color: '#1d2a20' },
    custom_css: { lang: 'css', source: '…', hash: 's', compiled: '.isp-page .isp-header__logo { color: rgb(9, 9, 9); }' },
    shared: [
      sec('announcement', 'announcement', 'top', 'static', { messages: ['Site-wide notice'] }),
      sec('header', 'header', 'top', 'logo-left', { logo_text: 'Garden Site', links: [{ label: 'Shop', url: '/s/garden/shop' }, { label: 'About', url: '/s/garden/about' }] }, { search: 'box' }),
      sec('footer', 'footer', 'bottom', 'simple', { text: 'Garden Site footer' }),
    ],
    home_page_id: 'home', search_page_id: 'shop', default_source: { index_id: INDEX_ID },
  },
};

const img = n => `${MOCK_URL}/img/${n}.svg`;
const child = (id, type, variant, content = {}, settings = {}) => {
  const s = sec(id, type, undefined, variant, content, settings);
  delete s.region;
  return s;
};

/** A content page with every content section (docs/style.md PR 7). */
export const VISIT_SECTIONS = [
  sec('hero', 'hero', 'lead', 'centered', { title: 'Visit the nursery' }, { search: false }),
  sec('info', 'info-strip', 'lead', 'inline', { items: [
    { icon: '🕘', label: 'Hours', value: 'Daily 9–6' },
    { icon: '📍', label: 'Address', value: '12 Fern Lane', link: 'https://maps.test/fern' },
    { icon: '☎', label: 'Phone', value: '555-0100', link: 'tel:5550100' },
  ] }),
  sec('features', 'feature-cards', 'main', 'grid-3', { title: 'At the nursery', cards: [
    { image: img(1), eyebrow: 'Outdoors', title: 'Pond plants', text: 'Lilies and rushes for every pond.', link: '/s/garden/shop?q=pond', link_label: 'Shop pond' },
    { image: img(2), eyebrow: 'Indoors', title: 'Houseplants', text: 'Easy-care plants for bright rooms.', link: '/s/garden/shop?q=planter' },
    { image: img(3), eyebrow: 'Classes', title: 'Workshops', text: 'Potting and pruning on weekends.' },
  ] }, { image_ratio: 'landscape' }),
  sec('story', 'image-text', 'main', 'image-right', { image: img(4), eyebrow: 'Since 1998', title: 'Grown here',
    text: 'We grow **most of our plants** on site.\n\nRead [our story](/s/garden/about).',
    buttons: [{ label: 'Plan a visit', url: '/s/garden/visit' }, { label: 'Shop', url: '/s/garden/shop' }] }),
  sec('cols', 'columns', 'main', 'equal', {}, { gap: 'm' }),
  sec('events', 'event-list', 'main', 'numbered', { title: 'Coming up', items: [
    { date: 'Sat 3 May', title: 'Spring fair', text: 'Stalls, music and plant swaps.', link: '/s/garden/visit#fair' },
    { date: 'Sun 11 May', title: 'Bonsai basics' },
  ], view_all: { label: 'All events', url: '/s/garden/visit' } }),
  sec('paths', 'link-cards', 'tail', 'grid-4', { title: 'Explore', cards: [
    { image: img(5), title: 'Trees', link: '/s/garden/shop?q=tree' }, { image: img(6), title: 'Seeds', link: '/s/garden/shop?q=seed' },
    { image: img(7), title: 'Tools', link: '/s/garden/shop?q=tool' }, { image: img(8), title: 'Gifts', link: '/s/garden/shop?q=gift' },
  ] }, { image_ratio: 'square' }),
  sec('new', 'product-rail', 'tail', 'row', { title: 'New planters', query: 'planter', count: 4, shop_all: 'Shop planters' }),
  // Its index doesn't exist: the search fails and the rail is left out.
  sec('broken', 'product-rail', 'tail', 'row', { title: 'Broken rail', source: { index_id: 'missing-index' } }),
  sec('promo', 'banner', 'tail', 'text', { text: 'Free delivery over $50', link: '/s/garden/shop' }, { align: 'center' }),
  sec('gap', 'spacer', 'tail', 'default', {}, { height: 's' }),
  sec('news', 'newsletter', 'tail', 'card', { title: 'Garden notes', text: 'One email a month.', action: 'https://list.test/subscribe', button_label: 'Join' }),
];
VISIT_SECTIONS.find(s => s.id === 'cols').children = [
  [child('cols-text', 'content', 'markdown', { markdown: '## Parking\n\nFree parking behind the greenhouse.' })],
  [child('cols-text-2', 'content', 'markdown', { markdown: '## Access\n\n- Step-free paths\n- Wheelchairs to borrow' })],
];

export const SITE_PAGES = {
  home: page('home', 'content', [
    sec('hero', 'hero', 'lead', 'media-right', { eyebrow: 'Welcome', title: 'A garden shop', image: `${MOCK_URL}/img/5.svg` }, { search: false }),
  ]),
  shop: page('shop', 'search', [sec('filters', 'filters', 'aside', 'sidebar'), sec('results', 'results', 'main', 'grid')]),
  visit: page('visit', 'content', VISIT_SECTIONS),
  about: page('about', 'content', [sec('hero', 'hero', 'lead', 'centered', { title: 'About us' }, { search: false })],
              { hidden_shared: ['announcement'] }),
};
