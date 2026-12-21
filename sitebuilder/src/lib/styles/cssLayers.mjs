// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Cascade layers of a published page (docs/style.md §4.5). Each layer wins over
 * the ones before it for the same property, whatever the selector specificity:
 *
 *   isp-base      reset and typography defaults (pages/p/[id].astro)
 *   isp-sections  built-in component styles (wrapped by layerPreprocess below)
 *   isp-theme     the applied theme package's CSS
 *   isp-site      the site's custom CSS
 *   isp-page      the page's own custom CSS
 *
 * Names use hyphens: Svelte 4's CSS parser rejects dotted layer names.
 * Built-in styles must not use !important (it reverses layer order).
 */
export const LAYERS = ['isp-base', 'isp-sections', 'isp-theme', 'isp-site', 'isp-page'];

/** `@layer a, b, c;` — must be the first CSS on the page so the order holds. */
export const LAYER_ORDER = `@layer ${LAYERS.join(', ')};`;

/** Components drawn on published pages; builder UI styles stay unlayered. */
const PUBLISHED = /[\\/]src[\\/]components[\\/](renderer|sections)[\\/]/;

/** Svelte preprocessor: wrap published components' <style> in @layer isp-sections. */
export function layerPreprocess({ layer = 'isp-sections', include = PUBLISHED } = {}) {
  return {
    name: 'isp-css-layer',
    style({ content, filename }) {
      if (!filename || !include.test(filename) || !content.trim()) return;
      return { code: `@layer ${layer} {\n${content}\n}` };
    },
  };
}
