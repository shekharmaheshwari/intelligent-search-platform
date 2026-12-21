// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Page configs served by the mock ISP at /v1/pages/{id}/public. Each one is a
 * baseline case for the visual and functional tests. Only differences from the
 * defaults are listed; the Site Builder fills the rest (withDefaults).
 */
export const INDEX_ID    = 'idx_e2e';
export const PIPELINE_ID = 'pl_e2e';

const base = {
  index_id: INDEX_ID, pipeline_id: '',
  page_title: 'E2E Store', logo_text: 'E2E Store', slug: '',
  accent_color: '#6366f1',
  facets: ['product_type', 'vendor'],
  card: {
    image_field: 'images', title_field: 'title', price_field: 'price',
    subtitle_field: 'vendor', badge_field: 'product_type', url_field: 'url',
    show_price: true, show_in_stock: true,
  },
  grid: { desktop: 3, tablet: 2, mobile: 1, per_page: 12 },
  // AI overview and image search off: they need live models and add noise.
  features: { ai_overview: false, image_search: false },
  footer_text: 'E2E footer',
};

const page = (theme = {}, extra = {}) => ({ ...base, ...extra, theme: { font: 'system', ...theme } });

export const PAGES = {
  'basic':        page(),
  'hero-gradient': page({ hero_title: 'Find your next plant', hero_subtitle: 'Fresh picks every week', hero_style: 'gradient', announcement: 'Free local pickup' }),
  'hero-accent':  page({ hero_title: 'Accent hero', hero_style: 'accent', announcement_style: 'dark', announcement: 'Ships Monday to Wednesday' }),
  'hero-plain':   page({ hero_title: 'Plain hero', hero_style: 'plain', nav_style: 'accent', footer_style: 'dark' }),
  'hero-custom':  page({ hero_title: 'Custom hero', hero_style: 'custom', hero_bg: '#173d2a', hero_fg: '#fffdf8', card_style: 'shadow', button_shape: 'square' }),
  'dark':         page({ background: '#0f1115', surface: '#1a1d24', text_color: '#f3f4f6', hero_title: 'Dark scheme' }, { accent_color: '#818cf8' }),
  'dense':        page({ density: 'compact', card_style: 'flat', image_ratio: 'portrait', image_fit: 'cover', text_align: 'center', title_lines: 1 },
                       { grid: { desktop: 4, tablet: 3, mobile: 2, per_page: 12 } }),
  'chat':         page({ hero_title: 'With chat' }, { chat: { enabled: true, title: 'Plant helper', placeholder: 'Ask about plants…', starters: ['Low light plants?'], suggestions: false } }),
  'pipeline':     page({ hero_title: 'Pipeline tabs' }, { index_id: '', pipeline_id: PIPELINE_ID }),
};

// Pages for behaviour checks only (not in the visual baseline).
// custom_css.compiled is what the backend pipeline returns for the source.
export const STYLE_PAGES = {
  'custom-css': page({ hero_title: 'Custom CSS' }, { custom_css: {
    lang: 'css',
    source: ':root { --accent: rgb(200, 0, 0) } .isp-card__title { color: rgb(7, 8, 9) }',
    compiled: '.isp-page { --accent: rgb(200, 0, 0); }\n.isp-page .isp-card__title { color: rgb(7, 8, 9); }',
    hash: 'e2e',
  } }),
  // A theme was applied: its announcement is sample content, its CSS sits in isp-theme.
  'themed': page({}, {
    theme_css: { lang: 'css', source: '…', hash: 't',
      compiled: '.isp-page .isp-card__title { color: rgb(1, 1, 1); }\n.isp-page .isp-card__price { color: rgb(2, 2, 2); }' },
    custom_css: { lang: 'css', source: '…', hash: 'p', compiled: '.isp-page .isp-card__title { color: rgb(3, 3, 3); }' },
    layout: { aside: 'left', sections: [
      { id: 'announcement', role: 'announcement', type: 'announcement', region: 'top', visible: true, placeholder: true,
        content: { messages: ['Sample announcement'] }, style: { variant: 'static', settings: {} } },
      { id: 'header', role: 'header', type: 'header', region: 'top', visible: true, content: { logo_text: 'Themed' },
        style: { variant: 'logo-left', settings: {} } },
      { id: 'filters', role: 'filters', type: 'filters', region: 'aside', visible: true, content: {}, style: { variant: 'sidebar', settings: {} } },
      { id: 'results', role: 'results', type: 'results', region: 'main', visible: true, content: {}, style: { variant: 'grid', settings: {} } },
    ] },
  }),
  'forged-css': page({}, { custom_css: {
    lang: 'css', source: '', hash: 'e2e',
    compiled: '.isp-page .x { content: "</style><script>window.__pwned = 1</script>"; }',
  } }),
};
