// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, beforeEach } from 'vitest';
import { render } from '@testing-library/svelte';
import { get } from 'svelte/store';
import { config } from '../../src/lib/stores/builderStore';
import { defaultPageConfig } from '../../src/lib/types';
import { addSection, customiseLayout, layoutErrors, patchContent, setVisible } from '../../src/lib/controller/layoutController';
import { addChild, addColumn, columnTypes, moveChild, removeChild, removeColumn } from '../../src/lib/controller/columnsController';
import { SECTION_COMPONENTS, componentFor } from '../../src/components/sections/sectionComponents';
import { LAYOUT_RULES, type Section, type SectionType } from '../../src/lib/layout/schema';
import { SECTION_FIELDS } from '../../src/lib/layout/fields';

const sec = (type: string, content: Record<string, unknown> = {}, variant?: string, settings = {}): Section => ({
  id: type, role: type, type: type as SectionType, region: 'tail', visible: true, content,
  style: { variant: variant ?? LAYOUT_RULES.types[type as SectionType].variants[0], settings },
});
const draw = (s: Section) => render(componentFor(s.type, s.style.variant) as any, { props: { section: s } }).container;

describe('content section renderers', () => {
  it('every type in the rules has a renderer', () => {
    const missing = Object.keys(LAYOUT_RULES.types).filter(t => !SECTION_COMPONENTS[t as SectionType]);
    expect(missing).toEqual([]);
  });

  it('feature cards draw cards and drop unsafe links and images', () => {
    const el = draw(sec('feature-cards', { title: 'Visit', cards: [
      { title: 'Ponds', text: 'Water', link: '/ponds', image: 'https://img.test/a.jpg', link_label: 'See' },
      { title: 'Bad', link: 'javascript:alert(1)', image: 'javascript:x' },
    ] }, 'grid-3'));
    expect(el.querySelector('h2')!.textContent).toBe('Visit');
    expect(el.querySelectorAll('li')).toHaveLength(2);
    expect(el.querySelector('a.btn')!.getAttribute('href')).toBe('/ponds');
    expect(el.innerHTML).not.toContain('javascript:');
    expect(el.querySelectorAll('img')).toHaveLength(1);
  });

  it('draws nothing for an empty list', () => {
    for (const t of ['feature-cards', 'link-cards', 'info-strip', 'event-list']) {
      expect(draw(sec(t)).querySelector('section'), t).toBeNull();
    }
  });

  it('image-text renders markdown safely', () => {
    const el = draw(sec('image-text', { title: 'Hi', text: '**Bold** <script>x</script> [a](javascript:1)' }, 'image-left'));
    expect(el.querySelector('.md strong')!.textContent).toBe('Bold');
    expect(el.querySelector('script')).toBeNull();
    expect(el.innerHTML).not.toContain('javascript:');
  });

  it('newsletter needs an https action and posts an email field', () => {
    expect(draw(sec('newsletter', { action: 'http://list.test/s' })).querySelector('form')).toBeNull();
    const form = draw(sec('newsletter', { action: 'https://list.test/s', button_label: 'Join' })).querySelector('form')!;
    expect(form.getAttribute('action')).toBe('https://list.test/s');
    expect(form.getAttribute('method')).toBe('post');
    expect(form.querySelector('input[type=email][name=email]')).not.toBeNull();
  });

  it('event list numbers items and links view-all', () => {
    const el = draw(sec('event-list', { items: [{ date: 'May 1', title: 'Fair' }, { title: 'Talk' }],
                                        view_all: { label: 'All events', url: '/events' } }, 'numbered'));
    expect([...el.querySelectorAll('.n')].map(n => n.textContent)).toEqual(['01', '02']);
    expect(el.querySelector('a.all')!.getAttribute('href')).toBe('/events');
  });

  it('footer columns variant draws columns and legal links', () => {
    const el = draw(sec('footer', { columns: [{ title: 'Shop', links: [{ label: 'Plants', url: '/plants' }] }],
                                    legal: [{ label: 'Privacy', url: '/privacy' }] }, 'columns'));
    expect(el.querySelector('.isp-footer--columns h2')!.textContent).toBe('Shop');
    expect(el.querySelector('a[href="/privacy"]')).not.toBeNull();
  });

  it('columns draw their children side by side', () => {
    const s = { ...sec('columns', {}, 'wide-left'), children: [[{ ...sec('content', { markdown: 'Left' }), id: 'a', region: undefined }],
                                                              [{ ...sec('spacer'), id: 'b', region: undefined }]] } as Section;
    const el = draw(s);
    expect(el.querySelectorAll('.isp-columns__column')).toHaveLength(2);
    expect(el.querySelector('.cols')!.getAttribute('style')).toContain('2fr 1fr');
    expect(el.querySelector('.md')!.textContent).toContain('Left');
  });
});

describe('columns editing', () => {
  beforeEach(() => {
    config.set({ ...defaultPageConfig(), index_id: 'idx', layout: null });
    layoutErrors.set([]);
    customiseLayout();
  });
  const cols = () => get(config).layout!.sections.find(s => s.type === 'columns')!.children!;

  it('adds a two-column container and children', () => {
    const id = addSection('columns', 'tail')!;
    expect(cols()).toEqual([[], []]);
    const a = addChild(id, 0, 'content')!;
    const b = addChild(id, 0, 'image-text')!;
    expect(cols()[0].map(s => s.id)).toEqual([a, b]);
    expect(cols()[0][0].region).toBeUndefined();
    moveChild(id, b, -1);
    expect(cols()[0].map(s => s.id)).toEqual([b, a]);
    expect(patchContent(a, { markdown: 'Hello' })).toBe(true);           // edits reach children
    expect(cols()[0][1].content.markdown).toBe('Hello');
    setVisible(a, false);
    expect(cols()[0][1].visible).toBe(false);
    removeChild(id, a);
    expect(cols()[0].map(s => s.id)).toEqual([b]);
  });

  it('keeps 2–4 columns and refuses types that cannot nest', () => {
    const id = addSection('columns', 'tail')!;
    removeColumn(id);
    expect(cols()).toHaveLength(2);
    addColumn(id); addColumn(id); addColumn(id);
    expect(cols()).toHaveLength(4);
    expect(addChild(id, 0, 'results')).toBeNull();
    expect(addChild(id, 0, 'columns')).toBeNull();
    expect(columnTypes()).not.toContain('header');
    expect(columnTypes()).toContain('feature-cards');
  });
});

describe('items fields', () => {
  it('sub-fields have keys and labels', () => {
    for (const f of Object.values(SECTION_FIELDS).flatMap(t => [...t!.content, ...t!.settings])) {
      if (f.field.kind === 'items') for (const sub of f.field.fields) expect(sub.key && sub.label).toBeTruthy();
    }
  });
});
