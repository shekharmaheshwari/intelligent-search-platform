// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * A theme package applied to a site (docs/style.md §6.1): its colours, fonts and
 * theme CSS become the site's look, which every page in the site is drawn with
 * (lib/sites/compose.ts). Section layouts stay per page: apply the package to a
 * page in the builder to take its sections too.
 */
import { defaultTheme } from '../types.js';
import type { ThemePackage } from '../themes/package.js';
import type { ThemeRecord } from '../repository/themesRepository.js';
import { PRESETS } from '../../themes/index.js';
import type { SiteConfig } from './types.js';

export function siteLookFrom(pkg: ThemePackage, site: SiteConfig): Pick<SiteConfig, 'theme' | 'accent_color' | 'theme_css'> {
  // Store-specific values (logo, …) are the site's own and survive the switch.
  const keep = { logo_image: site.theme.logo_image, logo_height: site.theme.logo_height };
  return {
    theme:        { ...defaultTheme(), ...pkg.theme, ...keep },
    accent_color: pkg.accent_color || site.accent_color,
    // The backend compiles the source again when the site is saved.
    theme_css:    pkg.custom_css?.source ? { lang: pkg.custom_css.lang, source: pkg.custom_css.source, compiled: '', hash: '' } : null,
  };
}

/** Whether the site already has this package's look, ignoring the site's own logo. */
export function hasLookOf(pkg: ThemePackage, site: SiteConfig): boolean {
  const have = { ...defaultTheme(), ...site.theme };      // older sites may not have every setting saved
  const look = siteLookFrom(pkg, { ...site, theme: have });
  return look.accent_color.toLowerCase() === site.accent_color.toLowerCase()
    && (look.theme_css?.source ?? '').trim() === (site.theme_css?.source ?? '').trim()
    && Object.entries(look.theme).every(([k, v]) => (have as unknown as Record<string, unknown>)[k] === v);
}

export interface ThemeChoice { key: string; name: string; pkg: ThemePackage; saved: boolean }

/** Every theme a site can use: built in, then the saved library. */
export function themeChoices(library: ThemeRecord[]): ThemeChoice[] {
  return [
    ...PRESETS.map((pkg, i) => ({ key: `preset:${i}`, name: pkg.name, pkg, saved: false })),
    ...library.map(t => ({ key: `lib:${t.id}`, name: t.name, pkg: t.package, saved: true })),
  ];
}

/** The theme a site is using. The site stores only the look, so themes are compared with it. */
export function themeOf(site: SiteConfig, library: ThemeRecord[]): ThemeChoice | undefined {
  return themeChoices(library).find(t => hasLookOf(t.pkg, site));
}
