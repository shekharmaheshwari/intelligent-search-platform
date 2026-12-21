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
