// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Custom CSS on a published page (docs/style.md §4). Only `compiled` is used:
 * the backend produced it from source (scoped to `.isp-page`, names namespaced,
 * URLs and markup checked). `source` is never rendered.
 */
import type { LayerName } from './layerNames.js';

export interface CustomCss {
  lang:     'css' | 'scss';
  source:   string;
  compiled: string;
  hash:     string;
}

/** `<style>` element holding compiled CSS in its cascade layer, or '' when there is none. */
export function customCssTag(css: CustomCss | null | undefined, layer: LayerName, owner: string): string {
  const compiled = css?.compiled?.trim();
  if (!compiled) return '';
  // Already checked by the backend; escaping `<` keeps a <style> breakout impossible here too.
  const safe = compiled.replace(/</g, '\\3c ');
  return `<style data-isp-css="${owner}">@layer ${layer} {\n${safe}\n}</style>`;
}
