// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, beforeEach } from 'vitest';
import { get } from 'svelte/store';
import { config } from '../../src/lib/stores/builderStore';
import { defaultPageConfig } from '../../src/lib/types';
import {
  addSection, addableTypes, customiseLayout, layoutErrors, moveSection, moveToRegion, patchContent, patchSettings,
  removeSection, resetLayout, setAside, setVariant,
} from '../../src/lib/controller/layoutController';
import { SECTION_FIELDS } from '../../src/lib/layout/fields';
import { LAYOUT_RULES } from '../../src/lib/layout/schema';

const layout = () => get(config).layout!;
const ids = (region: string) => layout().sections.filter(s => s.region === region).map(s => s.id);

describe('layoutController', () => {
  beforeEach(() => {
    config.set({ ...defaultPageConfig(), index_id: 'idx', layout: null });
    layoutErrors.set([]);
  });

  it('customise copies the automatic layout; reset goes back', () => {
    customiseLayout();
    expect(ids('main')).toEqual(['results']);
    expect(ids('aside')).toEqual(['filters']);
    resetLayout();
    expect(get(config).layout).toBeNull();
  });

  it('adds sections only where the rules allow', () => {
    customiseLayout();
    expect(addableTypes('top')).toContain('announcement');
    expect(addableTypes('top')).not.toContain('header');            // already has one
    expect(addableTypes('main')).not.toContain('results');
    const id = addSection('announcement', 'top');
    expect(id).toBe('announcement');
    expect(addableTypes('top')).not.toContain('announcement');
    expect(addSection('banner', 'lead')).toBe('banner');
    expect(addSection('banner', 'lead')).toBe('banner-2');
  });

  it('refuses changes that break the rules and says why', () => {
    customiseLayout();
    expect(setVariant('filters', 'top-bar')).toBe(false);           // top-bar belongs in main
    expect(get(layoutErrors).join()).toContain('goes in main');
    expect(layout().sections.find(s => s.id === 'filters')!.style.variant).toBe('sidebar');
    // moving it to main first, then switching, works
    expect(moveToRegion('filters', 'main')).toBe(false);            // a sidebar can't be in main…
    expect(setVariant('filters', 'drawer')).toBe(false);            // …nor a drawer in the aside
  });

  it('structural sections stay; others are removed', () => {
    customiseLayout();
    removeSection('results');
    expect(ids('main')).toEqual(['results']);
    removeSection('footer');
    expect(ids('bottom')).toEqual([]);
  });

  it('moves within a region and sets content and settings', () => {
    customiseLayout();
    addSection('announcement', 'top');
    expect(ids('top')).toEqual(['header', 'announcement']);
    moveSection('announcement', -1);
    expect(ids('top')).toEqual(['announcement', 'header']);
    patchContent('announcement', { messages: ['Hi'] });
    patchSettings('announcement', { interval: 4 });
    setVariant('announcement', 'rotating');
    const a = layout().sections.find(s => s.id === 'announcement')!;
    expect(a).toMatchObject({ content: { messages: ['Hi'] }, style: { variant: 'rotating', settings: { interval: 4 } } });
    patchContent('announcement', { messages: undefined });
    expect(layout().sections.find(s => s.id === 'announcement')!.content).toEqual({});
    setAside('right');
    expect(layout().aside).toBe('right');
  });

  it('rejects unsafe links like the backend does', () => {
    customiseLayout();
    expect(patchContent('header', { links: [{ label: 'x', url: 'javascript:alert(1)' }] })).toBe(false);
    expect(patchContent('header', { links: [{ label: 'Plants', url: '/plants' }] })).toBe(true);
  });
});

describe('editor fields', () => {
  it('only use keys the rules allow', () => {
    for (const [type, f] of Object.entries(SECTION_FIELDS)) {
      const spec = LAYOUT_RULES.types[type as keyof typeof LAYOUT_RULES.types];
      for (const c of f!.content) expect(spec.content, `${type}.${c.key}`).toContain(c.key);
      for (const s of f!.settings) expect(spec.style, `${type}.${s.key}`).toContain(s.key);
      for (const x of [...f!.content, ...f!.settings]) for (const v of x.variants ?? []) expect(spec.variants).toContain(v);
    }
  });
});
