// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Page templates (docs/style.md §6.3): starting layouts for content pages.
 * Sample text is marked `placeholder`, so it shows in the builder preview but
 * not on the published page until it is edited (same rule as theme packages).
 * Header, footer and announcement are left out for pages in a site, which
 * get them from the site's shared sections. Product rails are kept only in a
 * site (they use its default source; a stand-alone page would need one picked first).
 */
import type { Section, SectionType } from '../layout/schema.js';
import { LAYOUT_RULES } from '../layout/schema.js';

export type TemplateId = 'home' | 'about' | 'landing';

export interface PageTemplate { id: TemplateId; label: string; description: string; build: () => Section[] }

const SHARED = new Set<SectionType>(['announcement', 'header', 'footer']);

function s(id: string, type: SectionType, region: Section['region'], content: Record<string, unknown> = {},
           variant?: string, settings: Record<string, unknown> = {}): Section {
  return { id, role: id, type, region, visible: true, content, placeholder: Object.keys(content).length > 0,
           style: { variant: variant ?? LAYOUT_RULES.types[type].variants[0], settings } };
}

const header = () => s('header', 'header', 'top', {}, 'logo-left', { search: 'none' });
const footer = () => s('footer', 'footer', 'bottom', { text: '© Your store' }, 'columns');

export const PAGE_TEMPLATES: PageTemplate[] = [
  {
    id: 'home', label: 'Home', description: 'Hero, store info, features, events, pathways, a product rail and sign-up.',
    build: () => [
      header(),
      s('hero', 'hero', 'lead', { eyebrow: 'Welcome', title: 'Your store, in one line', subtitle: 'Say what you sell and why people love it.',
        buttons: [{ label: 'Shop now', url: '/' }, { label: 'Visit us', url: '/' }], meta: 'Open daily 9–6' }, 'media-right', { search: false }),
      s('info', 'info-strip', 'lead', { items: [{ icon: '🕘', label: 'Hours', value: 'Daily 9–6' },
        { icon: '📍', label: 'Address', value: 'Your street, your town' }, { icon: '☎', label: 'Phone', value: 'Your number' }] }),
      s('features', 'feature-cards', 'main', { title: 'Why visit', cards: [
        { eyebrow: 'Feature', title: 'First thing you offer', text: 'A sentence about it.' },
        { eyebrow: 'Feature', title: 'Second thing you offer', text: 'A sentence about it.' },
        { eyebrow: 'Feature', title: 'Third thing you offer', text: 'A sentence about it.' }] }, 'grid-3'),
      s('events', 'event-list', 'main', { title: 'Coming up', items: [{ date: 'Date', title: 'Your first event' }, { date: 'Date', title: 'Your second event' }] }),
      s('paths', 'link-cards', 'tail', { title: 'Explore', cards: [{ title: 'Category one' }, { title: 'Category two' },
        { title: 'Category three' }, { title: 'Category four' }] }, 'grid-4'),
      s('new', 'product-rail', 'tail', { title: 'New arrivals', count: 8 }),
      s('visit', 'image-text', 'tail', { eyebrow: 'Visit', title: 'Come and see us', text: 'Directions, parking and opening hours.' }, 'image-left'),
      s('news', 'newsletter', 'tail', { title: 'Stay in touch', text: 'News and offers, now and then.', button_label: 'Sign up' }, 'card'),
      footer(),
    ],
  },
  {
    id: 'about', label: 'About / Visit', description: 'Your story, how to find you, and opening hours.',
    build: () => [
      header(),
      s('hero', 'hero', 'lead', { title: 'About us', subtitle: 'Who you are, in a sentence.' }, 'centered', { search: false }),
      s('story', 'image-text', 'main', { eyebrow: 'Our story', title: 'How it started', text: 'Tell your story here. **Bold** and [links](https://example.com) work.' }, 'image-right'),
      s('info', 'info-strip', 'main', { items: [{ icon: '🕘', label: 'Hours', value: 'Daily 9–6' }, { icon: '📍', label: 'Address', value: 'Your street' }] }, 'cards'),
      { ...s('cols', 'columns', 'main', {}, 'equal'), children: [
        [{ ...s('cols-1', 'content', undefined, { markdown: '## Getting here\n\nBus, train and parking details.' }, 'markdown') }],
        [{ ...s('cols-2', 'content', undefined, { markdown: '## Accessibility\n\n- Step-free entrance\n- Accessible toilets' }, 'markdown') }],
      ] },
      footer(),
    ],
  },
  {
    id: 'landing', label: 'Landing', description: 'One campaign: a big hero, a few points, a banner and sign-up.',
    build: () => [
      header(),
      s('hero', 'hero', 'lead', { title: 'Your campaign headline', subtitle: 'One sentence on what is on offer.', buttons: [{ label: 'Shop the offer', url: '/' }] },
        'media-left', { search: false, title_size: 'xl' }),
      s('points', 'feature-cards', 'main', { cards: [{ title: 'Point one', text: 'Why it matters.' }, { title: 'Point two', text: 'Why it matters.' }] }, 'grid-2'),
      s('banner', 'banner', 'main', { text: 'Limited time only' }, 'text'),
      s('more', 'image-text', 'tail', { title: 'The details', text: 'Terms, dates and anything else people should know.' }, 'full-bleed'),
      s('news', 'newsletter', 'tail', { title: 'Get the next offer first', button_label: 'Sign up' }, 'inline'),
      footer(),
    ],
  },
];

/** A template's sections, without shared types when the page is in a site. */
export function templateSections(id: TemplateId, inSite: boolean): Section[] {
  const t = PAGE_TEMPLATES.find(x => x.id === id);
  if (!t) return [];
  const sections = structuredClone(t.build());
  for (const sec of sections) for (const col of sec.children ?? []) for (const c of col) delete c.region;
  return inSite ? sections.filter(x => !SHARED.has(x.type)) : sections.filter(x => x.type !== 'product-rail');
}
