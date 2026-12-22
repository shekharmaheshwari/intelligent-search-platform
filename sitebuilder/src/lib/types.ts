// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
import type { CustomCss } from './styles/customCss.js';
import type { PageLayout } from './layout/schema.js';
export interface CardConfig {
  image_field:    string;
  title_field:    string;
  price_field:    string;
  subtitle_field: string;
  badge_field:    string;
  url_field:      string;
  show_price:     boolean;
  show_in_stock:  boolean;
}

export interface GridConfig {
  desktop:  2 | 3 | 4 | 5;
  tablet:   1 | 2 | 3;
  mobile:   1 | 2;
  per_page: 6 | 9 | 12 | 24;
}

export interface ChatConfig {
  enabled:     boolean;
  title:       string;
  placeholder: string;
  starters:    string[];
  /** Typeahead in the chat input; a picked suggestion runs a direct search, not an LLM call. */
  suggestions: boolean;
}

export type SearchMode = 'hybrid' | 'semantic' | 'lexical';
export type SortKey    = 'relevance' | 'price_asc' | 'price_desc' | 'popularity';

/** ISP search features shown on the published page. */
export interface FeaturesConfig {
  search_mode:      SearchMode;
  show_mode_toggle: boolean;
  ai_overview:      boolean;
  /** Camera button — only appears when the index also has image search enabled in ISP. */
  image_search:     boolean;
  sort:             boolean;
  /** Price-band facet filtered server-side on card.price_field. */
  price_filter:     boolean;
  quick_view:       boolean;
}

export type PageWidth = 'narrow' | 'standard' | 'wide' | 'full';
export type FontKey   = 'inter' | 'system' | 'dm_sans' | 'poppins' | 'lora' | 'playfair'
  | 'oswald' | 'work_sans' | 'anonymous_pro' | 'inter_tight' | 'space_grotesk';

/** Look of the published page. Defaults reproduce the built-in style. */
export interface ThemeConfig {
  /** Logo: https URL or an uploaded image as a data URL ('' = text only). */
  logo_image:         string;
  logo_height:        number;
  /** Header items, each shown/hidden on its own: logo image, store name (and nav_search). */
  show_logo:          boolean;
  show_logo_text:     boolean;
  /** Text of the bar above the nav ('' = hidden). */
  announcement:       string;
  announcement_style: 'accent' | 'dark' | 'light' | 'custom';
  announce_bg:        string;
  announce_fg:        string;
  hero_title:         string;
  hero_subtitle:      string;
  hero_style:         'gradient' | 'plain' | 'accent' | 'image' | 'custom';
  hero_bg:            string;
  hero_fg:            string;
  hero_image:         string;
  button_shape:       'pill' | 'rounded' | 'square';
  price_color:        'text' | 'accent' | 'custom';
  price_hex:          string;
  badge_style:        'light' | 'accent' | 'dark' | 'custom';
  badge_bg:           string;
  badge_fg:           string;
  footer_style:       'light' | 'dark' | 'accent' | 'custom';
  footer_bg:          string;
  footer_fg:          string;
  page_width:   PageWidth;
  /** Gutter left and right of the content ('none' = edge to edge). */
  side_padding: 'none' | 'small' | 'normal';
  background:   string;
  /** Cards, sidebar, nav and search bar. */
  surface:      string;
  text_color:   string;
  font:         FontKey;
  density:      'compact' | 'comfortable';
  /** Compact search box in the header. */
  nav_search:   boolean;
  nav_style:    'light' | 'accent' | 'custom';
  nav_bg:       string;
  nav_fg:       string;
  card_style:   'bordered' | 'shadow' | 'flat';
  card_radius:  number;
  image_ratio:  'square' | 'portrait' | 'landscape';
  image_fit:    'cover' | 'contain';
  title_lines:  1 | 2 | 3;
  text_align:   'left' | 'center';
  hover_effect: boolean;
  /** Headings and body text; '' = use `font`. */
  font_heading:   FontKey | '';
  font_body:      FontKey | '';
  eyebrow_case:   'upper' | 'none';
  chip_style:     'outline' | 'filled' | 'soft';
  /** Background of the top filter bar ('' = surface). */
  filter_bar_bg:  string;
  badge_position: 'top-left' | 'top-right' | 'bottom-left';
  in_stock:       string;
  low_stock:      string;
  sold_out:       string;
  /** Result cards: image, title and price, or the image alone. */
  card_layout:    'standard' | 'image-only';
}

export function defaultTheme(): ThemeConfig {
  return {
    logo_image:         '',
    logo_height:        32,
    show_logo:          true,
    show_logo_text:     true,
    announcement:       '',
    announcement_style: 'accent',
    announce_bg:        '#111827',
    announce_fg:        '#ffffff',
    hero_title:         '',
    hero_subtitle:      '',
    hero_style:         'gradient',
    hero_bg:            '#eef2ff',
    hero_fg:            '#111827',
    hero_image:         '',
    button_shape:       'pill',
    price_color:        'text',
    price_hex:          '#111827',
    badge_style:        'light',
    badge_bg:           '#ffffff',
    badge_fg:           '#111827',
    footer_style:       'light',
    footer_bg:          '#111827',
    footer_fg:          '#e5e7eb',
    page_width:   'wide',
    side_padding: 'normal',
    background:   '#f7f7f9',
    surface:      '#ffffff',
    text_color:   '#111827',
    font:         'inter',
    density:      'comfortable',
    nav_search:   true,
    nav_style:    'light',
    nav_bg:       '#111827',
    nav_fg:       '#ffffff',
    card_style:   'bordered',
    card_radius:  14,
    image_ratio:  'square',
    image_fit:    'contain',
    title_lines:  2,
    text_align:   'left',
    hover_effect: true,
    font_heading:   '',
    font_body:      '',
    eyebrow_case:   'upper',
    chip_style:     'outline',
    filter_bar_bg:  '',
    badge_position: 'top-left',
    in_stock:       '#15803d',
    low_stock:      '#b45309',
    sold_out:       '#b91c1c',
    card_layout:    'standard',
  };
}

export interface Block {
  id:      string;
  type:    'nav' | 'search' | 'grid' | 'footer';
  visible: boolean;
}

/** Settings for one tab of a pipeline page. */
export interface TabConfig {
  /** Sidebar facets on this tab; null/absent = every facet field of that source. */
  facets?: string[] | null;
  /** Chat on this tab, answered from that source's index (never on the All tab). */
  chat?:   Partial<ChatConfig>;
}

export interface PageConfig {
  /** The page searches one index… */
  index_id:     string;
  /** …or one ISP pipeline (several indexes, a tab each). Exactly one is set. */
  pipeline_id:  string;
  page_title:   string;
  slug:         string;
  accent_color: string;
  logo_text:    string;
  facets:       string[];
  card:         CardConfig;
  grid:         GridConfig;
  chat:         ChatConfig;
  features:     FeaturesConfig;
  theme:        ThemeConfig;
  blocks:       Block[];
  footer_text:  string;
  /** Pipeline pages: settings per tab, keyed by the source's index id. */
  tabs:         Record<string, TabConfig>;
  /** Sections in regions (lib/layout). Null/absent = derived from `blocks` (lib/layout/legacy.ts). */
  layout?:      PageLayout | null;
  custom_css?:  CustomCss | null;
  /** CSS of the applied theme package (isp-theme layer); compiled on save. */
  theme_css?:   CustomCss | null;
  /** Site CSS (isp-site layer), set when a page is shown as part of its site. */
  site_css?:    CustomCss | null;
  /** Search pages run a search; content pages (in a site) don't. */
  kind?:        'search' | 'content';
  site_id?:     string;
  /** Roles of the site's shared sections hidden on this page. */
  hidden_shared?: string[];
  /** The template the page was started from: "builtin:<id>" or "saved:<id>". */
  template_id?:   string;
}

export interface PageRecord {
  id:          string;
  index_id:    string;
  pipeline_id: string;
  slug:     string;
  config:   PageConfig;
  url:      string;
}

/** An ISP pipeline as listed by /v1/pipelines (the fields the builder uses). */
export interface ISPPipeline {
  id:      string;
  slug:    string;
  name:    string;
  sources: { index_id: string; label: string; enabled: boolean }[];
}

// Shape of an ISP index returned by /v1/indexes
export interface ISPIndex {
  id:           string;
  name:         string;
  field_config: FieldConfig[];
}

export interface FieldConfig {
  name:       string;
  type:       string;
  searchable: boolean;
  facet:      boolean;
}

export interface CustomerAction {
  type:              'view' | 'cart' | 'purchase' | 'search' | 'category';
  item_id?:          string;
  item_type?:        string;
  category?:         string;
  manufacturer?:     string;
  form_factor?:      string;
  price_tier?:       'budget' | 'mid' | 'premium';
  sub_category?:     string;
  compatible_device?: string;
  os_family?:        string;
  query?:            string;
  weight?:           number;
  timestamp?:        number;
  /** Index-specific affinity keys (e.g. product_type, vendor) — ISP keeps extra fields. */
  [key: string]:     unknown;
}

/** One personalisation dimension from an ISP index's `affinity_dimensions` config. */
export interface AffinityDimension {
  field:         string;
  enabled?:      boolean;
  boost?:        number;
  label?:        string;
  /** Action-dict key to write when it differs from the doc field name. */
  action_key?:   string | null;
  /** 'price' for price_tier; another numeric field's name for a generic {field}_tier; else null. */
  derived_from?: string | null;
  thresholds?:   { budget_max?: number; mid_max?: number; low_max?: number };
}

/** One typeahead entry from ISP GET /v1/suggest. */
export interface Suggestion {
  text:              string;
  type?:             string;
  score?:            number;
  /** 'link' suggestions navigate to `url` instead of searching. */
  mode?:             'link' | 'search';
  url?:              string;
  /** Docs to pin to the top (ISP `pinned_hits`) when this suggestion is searched. */
  featured_doc_ids?: string[];
}

export type FacetValue = { value: string; count: number };

export function defaultFeatures(): FeaturesConfig {
  return {
    search_mode:      'hybrid',
    show_mode_toggle: false,
    ai_overview:      true,
    image_search:     true,
    sort:             true,
    price_filter:     true,
    quick_view:       true,
  };
}

/** Fill settings added after a page was saved, so older configs still render. */
export function withDefaults(cfg: PageConfig): PageConfig {
  const d = defaultPageConfig();
  return {
    ...d, ...cfg,
    card:     { ...d.card,     ...cfg.card },
    grid:     { ...d.grid,     ...cfg.grid },
    chat:     { ...d.chat,     ...cfg.chat },
    features: { ...d.features, ...(cfg.features ?? {}) },
    theme:    { ...d.theme,    ...(cfg.theme ?? {}) },
    tabs:     cfg.tabs ?? {},
  };
}

export function defaultChat(): ChatConfig {
  return { enabled: false, title: 'Assistant', placeholder: 'Ask anything…', starters: [], suggestions: true };
}

export function defaultPageConfig(): PageConfig {
  return {
    index_id:     '',
    pipeline_id:  '',
    page_title:   'My Store',
    slug:         '',
    accent_color: '#6366f1',
    logo_text:    'My Store',
    facets:       [],
    card: {
      image_field:    'images',
      title_field:    'title',
      price_field:    'price',
      subtitle_field: 'vendor',
      badge_field:    'product_type',
      url_field:      '',
      show_price:     true,
      show_in_stock:  true,
    },
    grid: { desktop: 3, tablet: 2, mobile: 1, per_page: 12 },
    chat: defaultChat(),
    features: defaultFeatures(),
    theme:    defaultTheme(),
    blocks: [
      { id: 'nav',    type: 'nav',    visible: true },
      { id: 'search', type: 'search', visible: true },
      { id: 'grid',   type: 'grid',   visible: true },
      { id: 'footer', type: 'footer', visible: true },
    ],
    footer_text: '',
    tabs: {},
  };
}
