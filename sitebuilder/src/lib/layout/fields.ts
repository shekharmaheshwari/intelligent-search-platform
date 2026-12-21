// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Editor fields per section type: which content and style settings the
 * Sections panel shows, and how. Keys must exist in rules.json (a test checks);
 * types without an entry here show only visibility, variant and order.
 */
import type { SectionType } from './schema.js';

export type FieldKind =
  | { kind: 'text'; max?: number; multiline?: boolean }
  | { kind: 'image' }
  | { kind: 'url' }
  | { kind: 'lines'; max: number }                       // string[]: one per line
  | { kind: 'links'; max: number }                       // [{label, url}]
  | { kind: 'chips'; max: number }                       // [{label, query}]
  | { kind: 'toggle'; default?: boolean }
  | { kind: 'choice'; options: { value: string; label: string }[]; default: string }
  | { kind: 'number'; min: number; max: number; default: number }
  | { kind: 'markdown'; max: number }                    // safe subset, see helpers/markdown.ts
  | { kind: 'source' }                                   // {index_id} | {pipeline_id}
  | { kind: 'filters' }                                  // {field: [values]}, edited as "field: a, b" lines
  | { kind: 'link' }                                     // one {label, url}
  | { kind: 'items'; max: number; item: string; fields: FieldSpec[] };  // list of objects

export interface FieldSpec { key: string; label: string; field: FieldKind; hint?: string; variants?: string[] }

export interface TypeFields { label: string; content: FieldSpec[]; settings: FieldSpec[] }

const BACKGROUNDS = [
  { value: 'gradient', label: 'Gradient' }, { value: 'plain', label: 'Plain' },
  { value: 'accent', label: 'Accent' }, { value: 'custom', label: 'Colour' }, { value: 'image', label: 'Image' },
];
const SPLIT = ['media-right', 'media-left'];
const RATIO = { key: 'image_ratio', label: 'Image shape', field: { kind: 'choice' as const, default: 'landscape', options: [
  { value: 'landscape', label: 'Landscape' }, { value: 'square', label: 'Square' },
  { value: 'portrait', label: 'Portrait' }, { value: 'wide', label: 'Wide' }] } };
const SIZES = (d: string, opts: string[]) => ({ kind: 'choice' as const, default: d,
  options: opts.map(v => ({ value: v, label: v.toUpperCase() })) });
const ALIGN = { kind: 'choice' as const, default: 'center', options: [{ value: 'left', label: 'Left' }, { value: 'center', label: 'Centre' }] };
const TITLE: FieldSpec = { key: 'title', label: 'Title', field: { kind: 'text', max: 120 } };
const txt = (key: string, label: string, max: number, multiline = false): FieldSpec =>
  ({ key, label, field: { kind: 'text', max, multiline } });

export const SECTION_FIELDS: Partial<Record<SectionType, TypeFields>> = {
  announcement: {
    label: 'Announcement bar',
    content: [{ key: 'messages', label: 'Messages', field: { kind: 'lines', max: 6 }, hint: 'One per line; "rotating" shows them in turn.' }],
    settings: [
      { key: 'interval', label: 'Seconds per message', field: { kind: 'number', min: 3, max: 15, default: 5 }, variants: ['rotating'] },
      { key: 'arrows', label: 'Arrows', field: { kind: 'toggle' }, variants: ['rotating'] },
    ],
  },
  header: {
    label: 'Header',
    content: [
      { key: 'logo_text', label: 'Store name', field: { kind: 'text', max: 80 } },
      { key: 'logo_image', label: 'Logo image URL', field: { kind: 'image' } },
      { key: 'links', label: 'Links', field: { kind: 'links', max: 8 }, variants: ['logo-left', 'logo-center'] },
      { key: 'cart_url', label: 'Cart link', field: { kind: 'url' } },
    ],
    settings: [
      { key: 'search', label: 'Search', field: { kind: 'choice', default: 'box', options: [
        { value: 'box', label: 'Box' }, { value: 'icon', label: 'Icon' }, { value: 'none', label: 'None' }] } },
      { key: 'show_logo', label: 'Logo image', field: { kind: 'toggle', default: true } },
      { key: 'show_logo_text', label: 'Store name', field: { kind: 'toggle', default: true } },
      { key: 'sticky', label: 'Stick to the top', field: { kind: 'toggle', default: true } },
    ],
  },
  hero: {
    label: 'Hero',
    content: [
      { key: 'eyebrow', label: 'Eyebrow', field: { kind: 'text', max: 60 }, variants: SPLIT },
      { key: 'title', label: 'Title', field: { kind: 'text', max: 120 } },
      { key: 'subtitle', label: 'Subtitle', field: { kind: 'text', max: 240, multiline: true } },
      { key: 'image', label: 'Image URL', field: { kind: 'image' } },
      { key: 'buttons', label: 'Buttons', field: { kind: 'links', max: 3 }, variants: SPLIT },
      { key: 'chips', label: 'Search chips', field: { kind: 'chips', max: 12 }, variants: SPLIT, hint: 'Label, then the search it runs.' },
      { key: 'meta', label: 'Small print', field: { kind: 'text', max: 120 }, variants: SPLIT },
    ],
    settings: [
      { key: 'background', label: 'Background', field: { kind: 'choice', default: 'gradient', options: BACKGROUNDS } },
      { key: 'title_size', label: 'Title size', field: { kind: 'choice', default: 'l', options: [
        { value: 'm', label: 'M' }, { value: 'l', label: 'L' }, { value: 'xl', label: 'XL' }] }, variants: SPLIT },
      { key: 'count_chip', label: 'Product count', field: { kind: 'toggle' }, variants: SPLIT },
      { key: 'search', label: 'Search box', field: { kind: 'toggle', default: true } },
    ],
  },
  filters: {
    label: 'Filters',
    content: [],
    settings: [
      { key: 'show_count', label: 'Product count', field: { kind: 'toggle' }, variants: ['top-bar'] },
      { key: 'sort_in_bar', label: 'Sort in the bar', field: { kind: 'toggle' }, variants: ['top-bar'] },
    ],
  },
  results: { label: 'Results', content: [], settings: [] },
  footer: {
    label: 'Footer',
    content: [
      { key: 'text', label: 'Text', field: { kind: 'text', max: 300, multiline: true } },
      { key: 'columns', label: 'Columns', variants: ['columns'], field: { kind: 'items', max: 5, item: 'Column', fields: [
        txt('title', 'Heading', 60), txt('text', 'Text', 400, true),
        { key: 'links', label: 'Links', field: { kind: 'links', max: 8 } }] } },
      { key: 'social', label: 'Social links', field: { kind: 'links', max: 8 }, variants: ['columns'] },
      { key: 'legal', label: 'Legal links', field: { kind: 'links', max: 8 }, variants: ['columns'] },
    ],
    settings: [],
  },
  'info-strip': {
    label: 'Info strip',
    content: [{ key: 'items', label: 'Items', field: { kind: 'items', max: 8, item: 'Item', fields: [
      txt('icon', 'Icon (emoji)', 4), txt('label', 'Label', 60), txt('value', 'Value', 200),
      { key: 'link', label: 'Link', field: { kind: 'url' } }] } }],
    settings: [],
  },
  'feature-cards': {
    label: 'Feature cards',
    content: [TITLE, { key: 'cards', label: 'Cards', field: { kind: 'items', max: 12, item: 'Card', fields: [
      { key: 'image', label: 'Image URL', field: { kind: 'image' } }, txt('eyebrow', 'Eyebrow', 60), txt('title', 'Title', 120),
      txt('text', 'Text', 400, true), { key: 'link', label: 'Link', field: { kind: 'url' } }, txt('link_label', 'Button label', 40)] } }],
    settings: [RATIO],
  },
  'link-cards': {
    label: 'Link cards',
    content: [TITLE, { key: 'cards', label: 'Cards', field: { kind: 'items', max: 12, item: 'Card', fields: [
      { key: 'image', label: 'Image URL', field: { kind: 'image' } }, txt('title', 'Title', 80), txt('text', 'Text', 200),
      { key: 'link', label: 'Link', field: { kind: 'url' } }] } }],
    settings: [RATIO],
  },
  'image-text': {
    label: 'Image and text',
    content: [
      { key: 'image', label: 'Image URL', field: { kind: 'image' } }, txt('eyebrow', 'Eyebrow', 60), TITLE,
      { key: 'text', label: 'Text', field: { kind: 'markdown', max: 2000 } },
      { key: 'buttons', label: 'Buttons', field: { kind: 'links', max: 3 } },
    ],
    settings: [RATIO],
  },
  'event-list': {
    label: 'Event list',
    content: [TITLE, { key: 'items', label: 'Events', field: { kind: 'items', max: 12, item: 'Event', fields: [
      txt('date', 'Date', 60), txt('title', 'Title', 120), txt('text', 'Text', 300, true),
      { key: 'link', label: 'Link', field: { kind: 'url' } }] } },
      { key: 'view_all', label: 'View all link', field: { kind: 'link' } }],
    settings: [],
  },
  newsletter: {
    label: 'Newsletter',
    content: [TITLE, txt('text', 'Text', 300, true),
      { key: 'action', label: 'Sign-up form URL', field: { kind: 'url' }, hint: 'Your email provider\'s https form address; emails go straight there.' },
      txt('button_label', 'Button label', 30)],
    settings: [],
  },
  banner: {
    label: 'Banner',
    content: [{ key: 'image', label: 'Image URL', field: { kind: 'image' }, variants: ['image'] }, txt('text', 'Text', 200),
      { key: 'link', label: 'Link', field: { kind: 'url' } }],
    settings: [{ key: 'height', label: 'Height', field: SIZES('m', ['s', 'm', 'l']), variants: ['image'] },
      { key: 'align', label: 'Text', field: ALIGN }],
  },
  content: {
    label: 'Text',
    content: [{ key: 'markdown', label: 'Text', field: { kind: 'markdown', max: 20000 }, hint: '**bold**, *italic*, [link](https://…), ## heading, - list' }],
    settings: [{ key: 'width', label: 'Width', field: { kind: 'choice', default: 'normal', options: [
      { value: 'narrow', label: 'Narrow' }, { value: 'normal', label: 'Normal' }, { value: 'wide', label: 'Wide' }] } },
      { key: 'align', label: 'Align', field: { ...ALIGN, default: 'left' } }],
  },
  'product-rail': {
    label: 'Product rail',
    content: [TITLE,
      { key: 'source', label: 'Products from', field: { kind: 'source' } },
      { key: 'query', label: 'Search for', field: { kind: 'text', max: 200 }, hint: 'Empty shows the source\'s usual order.' },
      { key: 'filters', label: 'Filters', field: { kind: 'filters' }, hint: 'One per line, e.g. product_type: Tree, Shrub' },
      { key: 'count', label: 'Products', field: { kind: 'number', min: 1, max: 24, default: 8 } },
      txt('shop_all', '"Shop all" label', 40)],
    settings: [{ key: 'card', label: 'Cards', field: { kind: 'choice', default: 'standard', options: [
      { value: 'standard', label: 'Standard' }, { value: 'image-only', label: 'Image only' }] } }],
  },
  spacer: { label: 'Spacer', content: [], settings: [{ key: 'height', label: 'Height', field: SIZES('m', ['s', 'm', 'l', 'xl']) }] },
  columns: {
    label: 'Columns',
    content: [],
    settings: [{ key: 'gap', label: 'Gap', field: SIZES('m', ['s', 'm', 'l']) },
      { key: 'stack_below', label: 'Stack on', field: { kind: 'choice', default: 'tablet', options: [
        { value: 'tablet', label: 'Tablet and phone' }, { value: 'mobile', label: 'Phone only' }] } }],
  },
};

/** Fields that apply to a variant (fields without `variants` apply to all). */
export function fieldsFor(specs: FieldSpec[], variant: string): FieldSpec[] {
  return specs.filter(f => !f.variants || f.variants.includes(variant));
}

export function typeLabel(type: SectionType): string {
  return SECTION_FIELDS[type]?.label ?? type.replace(/-/g, ' ').replace(/^\w/, c => c.toUpperCase());
}
