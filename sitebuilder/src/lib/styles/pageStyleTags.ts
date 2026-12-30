// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * A page's theme variables and its custom CSS as <style> tags on `.isp-page`,
 * the theme first so the custom CSS can override it. The search page and the
 * product page use the same tags, so they look the same.
 */
import { themeStyle } from '../helpers/themeHelper.js';
import { customCssTag, type CustomCss } from './customCss.js';
import type { PageConfig } from '../types.js';

/** pdpCss: the product page's own CSS, after the page's (product pages only). */
export function pageStyleTags(cfg: PageConfig, pdpCss?: CustomCss | null): string {
  const vars = themeStyle(cfg.theme, cfg.accent_color).replace(/</g, '\\3c ');
  return `<style data-isp-theme>.isp-page { ${vars} }</style>${customCssTag(cfg.custom_css)}${customCssTag(pdpCss, 'pdp')}`;
}
