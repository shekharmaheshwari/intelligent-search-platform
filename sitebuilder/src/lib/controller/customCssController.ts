// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Page custom CSS in the builder: edit source, compile on the backend after a
 * pause, show problems, and put the compiled CSS on the draft so the canvas
 * shows it. Saving recompiles on the backend anyway; `compiled` here is preview only.
 */
import { get, writable } from 'svelte/store';
import { config, patchConfig } from '../stores/builderStore.js';
import { previewCss, CssProblemsError, type CssProblem } from '../repository/siteCssRepository.js';
import type { CustomCss } from '../styles/customCss.js';

export type CssStatus = 'idle' | 'compiling' | 'ok' | 'error';

export const cssStatus   = writable<CssStatus>('idle');
export const cssProblems = writable<CssProblem[]>([]);

const DEBOUNCE_MS = 500;
let timer: ReturnType<typeof setTimeout> | undefined;
let latest = 0;

function current(): CustomCss {
  return get(config).custom_css ?? { lang: 'css', source: '', compiled: '', hash: '' };
}

/** Update source or language; compiles after a short pause. */
export function editCustomCss(patch: Partial<Pick<CustomCss, 'lang' | 'source'>>): void {
  patchConfig({ custom_css: { ...current(), ...patch } });
  clearTimeout(timer);
  timer = setTimeout(compileNow, DEBOUNCE_MS);
}

export async function compileNow(): Promise<void> {
  const css = current();
  const run = ++latest;
  if (!css.source.trim()) {
    patchConfig({ custom_css: { ...css, compiled: '', hash: '' } });
    cssProblems.set([]); cssStatus.set('idle');
    return;
  }
  cssStatus.set('compiling');
  try {
    const out = await previewCss(css.source, css.lang, 'page');
    if (run !== latest) return;                       // a newer edit is compiling
    patchConfig({ custom_css: { ...current(), compiled: out.compiled, hash: out.hash } });
    cssProblems.set([]); cssStatus.set('ok');
  } catch (e) {
    if (run !== latest) return;
    cssProblems.set(e instanceof CssProblemsError ? e.problems
      : [{ line: 0, column: 0, message: e instanceof Error ? e.message : String(e) }]);
    cssStatus.set('error');                           // the canvas keeps the last good CSS
  }
}
