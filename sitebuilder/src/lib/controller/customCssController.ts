// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Page custom CSS in the builder: edit source, compile on the backend after a
 * pause, show problems, and put the compiled CSS on the draft so the canvas
 * shows it. Saving recompiles on the backend anyway; `compiled` here is preview only.
 */
import { get, writable } from 'svelte/store';
import { config, patchConfig, savedPageId } from '../stores/builderStore.js';
import { previewCss, CssProblemsError, type CssProblem } from '../repository/siteCssRepository.js';
import type { CustomCss } from '../styles/customCss.js';

export type CssStatus = 'idle' | 'compiling' | 'ok' | 'error';

export const cssStatus   = writable<CssStatus>('idle');
export const cssProblems = writable<CssProblem[]>([]);

const DEBOUNCE_MS = 500;
let timer: ReturnType<typeof setTimeout> | undefined;
let latest = 0;

/** Drop any pending or in-flight compile: its result belongs to an older draft. */
function invalidate(): void { clearTimeout(timer); latest++; }

// Another page opened: nothing compiled for the previous one may land on it. (A new
// draft getting its id on first save is the same page, so that doesn't count.)
let shownId = '';
savedPageId.subscribe(id => {
  const saved = shownId === '' && id !== '';
  shownId = id;
  if (saved) return;
  invalidate(); cssProblems.set([]); cssStatus.set('idle');
});

function current(): CustomCss {
  return get(config).custom_css ?? { lang: 'css', source: '', compiled: '', hash: '' };
}

/** Update source or language; compiles after a short pause. */
export function editCustomCss(patch: Partial<Pick<CustomCss, 'lang' | 'source'>>): void {
  patchConfig({ custom_css: { ...current(), ...patch } });
  invalidate();
  timer = setTimeout(compileNow, DEBOUNCE_MS);
}

export async function compileNow(): Promise<void> {
  const css = current();
  const run = ++latest;
  /** The draft still has the source and language this compile was for, and nothing newer started. */
  const stillFor = () => {
    const now = current();
    return run === latest && now.source === css.source && now.lang === css.lang;
  };
  if (!css.source.trim()) {
    patchConfig({ custom_css: { ...css, compiled: '', hash: '' } });
    cssProblems.set([]); cssStatus.set('idle');
    return;
  }
  cssStatus.set('compiling');
  try {
    const out = await previewCss(css.source, css.lang, 'page');
    if (!stillFor()) return;                          // edited, or another page opened, meanwhile
    patchConfig({ custom_css: { ...current(), compiled: out.compiled, hash: out.hash } });
    cssProblems.set([]); cssStatus.set('ok');
  } catch (e) {
    if (!stillFor()) return;
    cssProblems.set(e instanceof CssProblemsError ? e.problems
      : [{ line: 0, column: 0, message: e instanceof Error ? e.message : String(e) }]);
    cssStatus.set('error');                           // the canvas keeps the last good CSS
  }
}
