// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * A template's look: colours, type and layout settings, theme CSS and its own
 * CSS/SCSS. Store content (logo, photos, copy) is left out, as in theme packages.
 * A page made from the template starts with this look; a site's theme still wins.
 */
import type { PageConfig, ThemeConfig } from '../types.js';
import type { CustomCss } from '../styles/customCss.js';
import { STORE_KEYS } from '../themes/package.js';

export interface TemplateLook {
  accent_color: string;
  theme:        Partial<ThemeConfig>;
  theme_css:    CustomCss | null;
  custom_css:   CustomCss | null;
}

/** Source only: ISP compiles CSS on save. */
const source = (css: CustomCss | null | undefined): CustomCss | null =>
  css?.source?.trim() ? { lang: css.lang, source: css.source, compiled: '', hash: '' } : null;

export function lookOf(cfg: Pick<PageConfig, 'accent_color' | 'theme' | 'theme_css' | 'custom_css'>): TemplateLook {
  const theme = Object.fromEntries(Object.entries(cfg.theme ?? {})
    .filter(([k]) => !(STORE_KEYS as readonly string[]).includes(k))) as Partial<ThemeConfig>;
  return { accent_color: cfg.accent_color ?? '', theme, theme_css: source(cfg.theme_css), custom_css: source(cfg.custom_css) };
}

/**
 * What a page takes from a template's look. The page keeps its own store content
 * (logo, hero image…); CSS is only replaced when the template has some.
 */
export function lookPatch(cfg: Pick<PageConfig, 'theme'>, look: TemplateLook | null | undefined): Partial<PageConfig> {
  if (!look) return {};
  return {
    ...(look.accent_color ? { accent_color: look.accent_color } : {}),
    theme: { ...cfg.theme, ...look.theme },
    ...(look.theme_css  ? { theme_css:  { ...look.theme_css } }  : {}),
    ...(look.custom_css ? { custom_css: { ...look.custom_css } } : {}),
  };
}
