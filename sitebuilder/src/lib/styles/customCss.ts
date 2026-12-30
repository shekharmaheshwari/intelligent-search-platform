// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * A page's custom CSS. Only `compiled` is rendered: the backend produced it from
 * source (scoped to `.isp-page`, URLs and markup checked). `source` is never rendered.
 */
export interface CustomCss {
  lang:     'css' | 'scss';
  source:   string;
  compiled: string;
  hash:     string;
}

/** `<style>` element holding the compiled CSS, or '' when there is none. */
export function customCssTag(css: CustomCss | null | undefined, kind: 'page' | 'pdp' = 'page'): string {
  const compiled = css?.compiled?.trim();
  if (!compiled) return '';
  // Already checked by the backend; escaping `<` keeps a <style> breakout impossible here too.
  return `<style data-isp-css="${kind}">\n${compiled.replace(/</g, '\\3c ')}\n</style>`;
}
