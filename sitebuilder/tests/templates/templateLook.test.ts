// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { lookOf, lookPatch } from '../../src/lib/templates/templateLook';
import { defaultPageConfig, defaultTheme } from '../../src/lib/types';

describe('template look', () => {
  it('keeps colours, type and CSS sources, but no store content or compiled CSS', () => {
    const cfg = { ...defaultPageConfig(), accent_color: '#2f6b3a',
      theme: { ...defaultTheme(), font: 'lora' as const, logo_image: 'data:image/png;base64,xx', hero_title: 'Shop' },
      custom_css: { lang: 'scss' as const, source: '$g: red; a { color: $g; }', compiled: 'a{color:red}', hash: 'h' },
      theme_css: { lang: 'css' as const, source: '  ', compiled: '', hash: '' } };
    const look = lookOf(cfg);
    expect(look.accent_color).toBe('#2f6b3a');
    expect(look.theme.font).toBe('lora');
    expect(look.theme).not.toHaveProperty('logo_image');
    expect(look.theme).not.toHaveProperty('hero_title');
    expect(look.custom_css).toEqual({ lang: 'scss', source: '$g: red; a { color: $g; }', compiled: '', hash: '' });
    expect(look.theme_css).toBeNull();
  });

  it('a page takes the look but keeps its own logo and its CSS when the template has none', () => {
    const page = { theme: { ...defaultTheme(), logo_image: 'data:logo' } };
    const patch = lookPatch(page, { accent_color: '#123456', theme: { font: 'lora' }, theme_css: null, custom_css: null });
    expect(patch.accent_color).toBe('#123456');
    expect(patch.theme).toMatchObject({ font: 'lora', logo_image: 'data:logo' });
    expect(patch).not.toHaveProperty('custom_css');
    expect(lookPatch(page, null)).toEqual({});
  });
});
